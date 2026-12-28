#include "pds/Hash.h"

#include <stdexcept>

namespace
{
    // What pds knows about each hash algorithm
    struct AlgorithmInfo
    {
        pds::HashAlgorithm Algorithm;
        uint64_t MultihashCode;
        size_t DigestSize;
        const char *Name;
    };

    constexpr AlgorithmInfo KnownAlgorithms[] = {
        { pds::HashAlgorithm::Xxh3_128, 0xb3e4, 16, "xxh3-128" },
        { pds::HashAlgorithm::Blake3, 0x1e, 32, "blake3" },
    };

    // Multihash varints are at most 9 bytes long
    constexpr size_t MaximumVarintSize = 9;

    const AlgorithmInfo &FindAlgorithm(pds::HashAlgorithm Algorithm)
    {
        for (const AlgorithmInfo &Info : KnownAlgorithms)
        {
            if (Info.Algorithm == Algorithm)
            {
                return Info;
            }
        }
        throw std::invalid_argument("Unknown hash algorithm");
    }

    const AlgorithmInfo *FindAlgorithmByCode(uint64_t MultihashCode)
    {
        for (const AlgorithmInfo &Info : KnownAlgorithms)
        {
            if (Info.MultihashCode == MultihashCode)
            {
                return &Info;
            }
        }
        return nullptr;
    }

    // Appends an unsigned varint: 7 bits per byte, lowest bits first, high bit set if more follow
    void AppendVarint(std::vector<uint8_t> &Bytes, uint64_t Value)
    {
        while (Value >= 0x80)
        {
            Bytes.push_back(static_cast<uint8_t>(Value | 0x80));
            Value >>= 7;
        }
        Bytes.push_back(static_cast<uint8_t>(Value));
    }

    // Reads an unsigned varint at Position, and moves Position past it.
    // Returns false if the bytes end too early, or the varint is too long.
    bool ReadVarint(std::span<const uint8_t> Bytes, size_t &Position, uint64_t &Value)
    {
        Value = 0;
        for (size_t ByteCount = 0; ByteCount < MaximumVarintSize; ++ByteCount)
        {
            if (Position >= Bytes.size())
            {
                return false;
            }

            const uint8_t Byte = Bytes[Position];
            ++Position;
            Value |= static_cast<uint64_t>(Byte & 0x7f) << (7 * ByteCount);

            const bool HasMoreBytes = (Byte & 0x80) != 0;
            if (!HasMoreBytes)
            {
                return true;
            }
        }
        return false;
    }
}

namespace pds
{
    std::string GetHashAlgorithmName(HashAlgorithm Algorithm)
    {
        return FindAlgorithm(Algorithm).Name;
    }

    bool IsHashAlgorithmBuiltIn(HashAlgorithm Algorithm)
    {
        switch (Algorithm)
        {
        case HashAlgorithm::Xxh3_128:
#ifdef PDS_WITH_XXHASH
            return true;
#else
            return false;
#endif
        case HashAlgorithm::Blake3:
#ifdef PDS_WITH_BLAKE3
            return true;
#else
            return false;
#endif
        }
        return false;
    }

    HashAlgorithm GetDefaultHashAlgorithm()
    {
        if (IsHashAlgorithmBuiltIn(HashAlgorithm::Xxh3_128))
        {
            return HashAlgorithm::Xxh3_128;
        }
        return HashAlgorithm::Blake3;
    }

    Hash Hash::FromDigest(HashAlgorithm Algorithm, std::span<const uint8_t> Digest)
    {
        // The digest length is fixed per algorithm
        const AlgorithmInfo &Info = FindAlgorithm(Algorithm);
        if (Digest.size() != Info.DigestSize)
        {
            throw std::invalid_argument("A " + std::string(Info.Name) + " digest must have "
                                        + std::to_string(Info.DigestSize) + " bytes");
        }

        // Multihash: algorithm code, digest length, digest
        Hash Result;
        Result.AlgorithmValue = Algorithm;
        AppendVarint(Result.Bytes, Info.MultihashCode);
        AppendVarint(Result.Bytes, Info.DigestSize);
        Result.DigestStart = Result.Bytes.size();
        Result.Bytes.insert(Result.Bytes.end(), Digest.begin(), Digest.end());
        return Result;
    }

    Hash Hash::FromMultihash(std::span<const uint8_t> Multihash)
    {
        // Read the algorithm code and the digest length
        size_t Position = 0;
        uint64_t MultihashCode = 0;
        uint64_t DigestSize = 0;
        if (!ReadVarint(Multihash, Position, MultihashCode) || !ReadVarint(Multihash, Position, DigestSize))
        {
            throw std::invalid_argument("The multihash is too short");
        }

        // The algorithm must be known, and the rest of the bytes must be the digest
        const AlgorithmInfo *Info = FindAlgorithmByCode(MultihashCode);
        if (Info == nullptr)
        {
            throw std::invalid_argument("The multihash uses an unknown algorithm");
        }
        if (DigestSize != Info->DigestSize || Multihash.size() - Position != DigestSize)
        {
            throw std::invalid_argument("The multihash digest has the wrong length");
        }

        return FromDigest(Info->Algorithm, Multihash.subspan(Position));
    }

    bool Hash::IsEmpty() const
    {
        return Bytes.empty();
    }

    HashAlgorithm Hash::Algorithm() const
    {
        return AlgorithmValue;
    }

    std::span<const uint8_t> Hash::Digest() const
    {
        return std::span<const uint8_t>(Bytes).subspan(DigestStart);
    }

    std::span<const uint8_t> Hash::Multihash() const
    {
        return Bytes;
    }

    std::string Hash::DigestHex() const
    {
        constexpr char HexDigits[] = "0123456789abcdef";

        std::string Text;
        for (uint8_t Byte : Digest())
        {
            Text.push_back(HexDigits[Byte >> 4]);
            Text.push_back(HexDigits[Byte & 0x0f]);
        }
        return Text;
    }

    std::string Hash::ToString() const
    {
        if (IsEmpty())
        {
            return "";
        }
        return GetHashAlgorithmName(AlgorithmValue) + ":" + DigestHex();
    }

    bool Hash::operator==(const Hash &Other) const
    {
        return Bytes == Other.Bytes;
    }

    std::strong_ordering Hash::operator<=>(const Hash &Other) const
    {
        return Bytes <=> Other.Bytes;
    }
}
