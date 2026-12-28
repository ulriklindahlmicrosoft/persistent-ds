#include "pds/FolderStore.h"

#include "pds/Hasher.h"

#include <fstream>
#include <string>
#include <vector>

namespace
{
    void WriteBytes(std::ofstream &File, std::span<const uint8_t> Bytes)
    {
        File.write(reinterpret_cast<const char *>(Bytes.data()), static_cast<std::streamsize>(Bytes.size()));
    }

    bool ReadBytes(std::ifstream &File, std::span<uint8_t> Bytes)
    {
        File.read(reinterpret_cast<char *>(Bytes.data()), static_cast<std::streamsize>(Bytes.size()));
        return static_cast<bool>(File);
    }
}

namespace pds
{
    FolderStore::FolderStore(std::filesystem::path Folder, HashAlgorithm Algorithm)
        : Folder(std::move(Folder))
        , Algorithm(Algorithm)
    {
    }

    EntityHeader FolderStore::ReadHeader(const Hash &EntityHash) const
    {
        const std::filesystem::path FilePath = GetFilePath(EntityHash);
        std::ifstream File(FilePath, std::ios::binary);
        if (!File)
        {
            throw std::runtime_error("Cannot open " + FilePath.string());
        }

        // Read the size prefix, which tells how large the header is
        std::vector<uint8_t> HeaderBytes(sizeof(flatbuffers::uoffset_t));
        if (!ReadBytes(File, HeaderBytes))
        {
            throw std::runtime_error("The entity " + EntityHash.ToString() + " is too short for a header");
        }

        const size_t HeaderSize = EntityFile::ReadHeaderSize(HeaderBytes);
        if (HeaderSize > std::filesystem::file_size(FilePath))
        {
            throw std::runtime_error("The entity " + EntityHash.ToString() + " has a damaged header");
        }

        // Read the rest of the header. The payload is never read.
        const size_t PrefixSize = HeaderBytes.size();
        HeaderBytes.resize(HeaderSize);
        if (!ReadBytes(File, std::span<uint8_t>(HeaderBytes).subspan(PrefixSize)))
        {
            throw std::runtime_error("Cannot read the header of " + EntityHash.ToString());
        }

        return EntityFile::ReadHeader(EntityFile::VerifyHeader(HeaderBytes));
    }

    bool FolderStore::VerifyHash(const Hash &EntityHash) const
    {
        auto File = MappedFile::Open(GetFilePath(EntityHash));

        Hasher FileHasher(EntityHash.Algorithm());
        FileHasher.Update(File->Bytes());
        return FileHasher.Finish() == EntityHash;
    }

    bool FolderStore::Contains(const Hash &EntityHash) const
    {
        return std::filesystem::exists(GetFilePath(EntityHash));
    }

    std::filesystem::path FolderStore::GetFilePath(const Hash &EntityHash) const
    {
        return Folder / GetHashAlgorithmName(EntityHash.Algorithm()) / EntityHash.DigestHex();
    }

    Hash FolderStore::WriteFile(std::span<const uint8_t> HeaderBytes, std::span<const uint8_t> PayloadBytes)
    {
        const std::vector<uint8_t> Padding(EntityFile::CountPaddingBytes(HeaderBytes.size()), 0);

        // Hash the file contents: header, padding and payload
        Hasher FileHasher(Algorithm);
        FileHasher.Update(HeaderBytes);
        FileHasher.Update(Padding);
        FileHasher.Update(PayloadBytes);
        Hash EntityHash = FileHasher.Finish();

        // An entity with this hash is already stored, so equal entities are stored once
        const std::filesystem::path FilePath = GetFilePath(EntityHash);
        if (std::filesystem::exists(FilePath))
        {
            return EntityHash;
        }

        // Write to a temporary file first, so that a file with the final name is always complete.
        // shortcut: two processes writing the same entity at the same time share the temporary
        // name. Use a unique temporary name if stores are shared between processes.
        std::filesystem::create_directories(FilePath.parent_path());
        std::filesystem::path TemporaryPath = FilePath;
        TemporaryPath += ".tmp";
        {
            std::ofstream File(TemporaryPath, std::ios::binary | std::ios::trunc);
            WriteBytes(File, HeaderBytes);
            WriteBytes(File, Padding);
            WriteBytes(File, PayloadBytes);
            File.close();
            if (!File)
            {
                throw std::runtime_error("Cannot write " + TemporaryPath.string());
            }
        }
        std::filesystem::rename(TemporaryPath, FilePath);

        return EntityHash;
    }

    void FolderStore::CheckPayloadType(const EntityFile &Parts, std::string_view ExpectedType)
    {
        const auto *PayloadType = Parts.Header().payload_type();
        const std::string_view StoredType = PayloadType ? PayloadType->string_view() : std::string_view();
        if (StoredType != ExpectedType)
        {
            throw std::runtime_error("The entity is a " + std::string(StoredType) + ", not a "
                                     + std::string(ExpectedType));
        }
    }
}
