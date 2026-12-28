#pragma once

#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <span>

namespace pds
{
    /// @brief A whole file mapped into memory, read-only.
    /// @details Pages are only loaded when they are read. Read-ahead is turned off, so reading a
    ///          few fields of a large file only loads the pages that hold them.
    class MappedFile
    {
    public:
        /// @brief Maps a file into memory.
        /// @details Throws std::runtime_error if the file cannot be opened, or is empty.
        static std::shared_ptr<const MappedFile> Open(const std::filesystem::path &FilePath);

        ~MappedFile();

        MappedFile(const MappedFile &) = delete;
        MappedFile &operator=(const MappedFile &) = delete;

        /// @brief Returns the bytes of the file.
        std::span<const uint8_t> Bytes() const;

    private:
        MappedFile() = default;

        const uint8_t *Data = nullptr;
        size_t Size = 0;

#ifdef _WIN32
        void *MappingHandle = nullptr;
#endif
    };
}
