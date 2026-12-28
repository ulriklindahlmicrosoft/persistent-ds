#include "pds/MappedFile.h"

#include <stdexcept>
#include <string>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#endif

namespace
{
    [[noreturn]] void ThrowCannotMap(const std::filesystem::path &FilePath, const std::string &Reason)
    {
        throw std::runtime_error("Cannot map the file " + FilePath.string() + ": " + Reason);
    }
}

namespace pds
{
#ifdef _WIN32

    std::shared_ptr<const MappedFile> MappedFile::Open(const std::filesystem::path &FilePath)
    {
        // Open the file. FILE_FLAG_RANDOM_ACCESS asks Windows not to read ahead.
        HANDLE FileHandle = CreateFileW(FilePath.c_str(),
                                        GENERIC_READ,
                                        FILE_SHARE_READ | FILE_SHARE_DELETE,
                                        nullptr,
                                        OPEN_EXISTING,
                                        FILE_FLAG_RANDOM_ACCESS,
                                        nullptr);
        if (FileHandle == INVALID_HANDLE_VALUE)
        {
            ThrowCannotMap(FilePath, "it cannot be opened");
        }

        // An empty file cannot be mapped
        LARGE_INTEGER FileSize = {};
        if (!GetFileSizeEx(FileHandle, &FileSize) || FileSize.QuadPart == 0)
        {
            CloseHandle(FileHandle);
            ThrowCannotMap(FilePath, "it is empty");
        }

        // Map the whole file. The mapping keeps the file open, so its handle can be closed.
        HANDLE MappingHandle = CreateFileMappingW(FileHandle, nullptr, PAGE_READONLY, 0, 0, nullptr);
        CloseHandle(FileHandle);
        if (MappingHandle == nullptr)
        {
            ThrowCannotMap(FilePath, "the mapping cannot be created");
        }

        void *Address = MapViewOfFile(MappingHandle, FILE_MAP_READ, 0, 0, 0);
        if (Address == nullptr)
        {
            CloseHandle(MappingHandle);
            ThrowCannotMap(FilePath, "the view cannot be mapped");
        }

        std::shared_ptr<MappedFile> File(new MappedFile());
        File->Data = static_cast<const uint8_t *>(Address);
        File->Size = static_cast<size_t>(FileSize.QuadPart);
        File->MappingHandle = MappingHandle;
        return File;
    }

    MappedFile::~MappedFile()
    {
        UnmapViewOfFile(Data);
        CloseHandle(MappingHandle);
    }

#else

    std::shared_ptr<const MappedFile> MappedFile::Open(const std::filesystem::path &FilePath)
    {
        int FileDescriptor = open(FilePath.c_str(), O_RDONLY | O_CLOEXEC);
        if (FileDescriptor < 0)
        {
            ThrowCannotMap(FilePath, "it cannot be opened");
        }

        // An empty file cannot be mapped
        struct stat FileStatus = {};
        if (fstat(FileDescriptor, &FileStatus) != 0 || FileStatus.st_size == 0)
        {
            close(FileDescriptor);
            ThrowCannotMap(FilePath, "it is empty");
        }

        // Map the whole file. The mapping keeps the file open, so the descriptor can be closed.
        const size_t FileSize = static_cast<size_t>(FileStatus.st_size);
        void *Address = mmap(nullptr, FileSize, PROT_READ, MAP_PRIVATE, FileDescriptor, 0);
        close(FileDescriptor);
        if (Address == MAP_FAILED)
        {
            ThrowCannotMap(FilePath, "mmap failed");
        }

        // Only load the pages that are read: no read-ahead
        madvise(Address, FileSize, MADV_RANDOM);

        std::shared_ptr<MappedFile> File(new MappedFile());
        File->Data = static_cast<const uint8_t *>(Address);
        File->Size = FileSize;
        return File;
    }

    MappedFile::~MappedFile()
    {
        munmap(const_cast<uint8_t *>(Data), Size);
    }

#endif

    std::span<const uint8_t> MappedFile::Bytes() const
    {
        return { Data, Size };
    }
}
