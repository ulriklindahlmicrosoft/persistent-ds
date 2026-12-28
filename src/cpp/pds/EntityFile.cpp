#include "pds/EntityFile.h"

#include <algorithm>
#include <stdexcept>

namespace
{
    [[noreturn]] void ThrowDamaged(const std::string &Reason)
    {
        throw std::runtime_error("The entity file is damaged: " + Reason);
    }
}

namespace pds
{
    flatbuffers::DetachedBuffer EntityFile::BuildHeader(std::string_view PayloadType,
                                                        std::vector<Hash> References,
                                                        uint64_t ItemIdCounter)
    {
        // Sort the references by their bytes, and remove duplicates
        std::sort(References.begin(), References.end());
        References.erase(std::unique(References.begin(), References.end()), References.end());

        flatbuffers::FlatBufferBuilder Builder;

        // Children must be created before the table that points to them
        std::vector<flatbuffers::Offset<fbs::Hash>> ReferenceOffsets;
        for (const Hash &Reference : References)
        {
            std::span<const uint8_t> Multihash = Reference.Multihash();
            auto MultihashBytes = Builder.CreateVector(Multihash.data(), Multihash.size());
            ReferenceOffsets.push_back(fbs::CreateHash(Builder, MultihashBytes));
        }
        auto ReferenceVector = Builder.CreateVector(ReferenceOffsets);
        auto PayloadTypeString = Builder.CreateString(PayloadType);

        fbs::HeaderBuilder HeaderBuilder(Builder);
        HeaderBuilder.add_format_version(FormatVersion);
        HeaderBuilder.add_payload_type(PayloadTypeString);
        HeaderBuilder.add_references(ReferenceVector);
        HeaderBuilder.add_item_id_counter(ItemIdCounter);
        Builder.FinishSizePrefixed(HeaderBuilder.Finish(), fbs::HeaderIdentifier());

        return Builder.Release();
    }

    size_t EntityFile::CountPaddingBytes(size_t HeaderSize)
    {
        const size_t Remainder = HeaderSize % PayloadAlignment;
        if (Remainder == 0)
        {
            return 0;
        }
        return PayloadAlignment - Remainder;
    }

    size_t EntityFile::ReadHeaderSize(std::span<const uint8_t> Bytes)
    {
        const size_t PrefixSize = sizeof(flatbuffers::uoffset_t);
        if (Bytes.size() < PrefixSize)
        {
            ThrowDamaged("it is too short for a header");
        }
        return PrefixSize + flatbuffers::ReadScalar<flatbuffers::uoffset_t>(Bytes.data());
    }

    const fbs::Header &EntityFile::VerifyHeader(std::span<const uint8_t> Bytes)
    {
        // The header must fit in the bytes
        const size_t HeaderSize = ReadHeaderSize(Bytes);
        if (HeaderSize > Bytes.size())
        {
            ThrowDamaged("the header is larger than the file");
        }

        // The file identifier tells that this is a pds entity file at all
        const size_t IdentifierEnd = 2 * sizeof(flatbuffers::uoffset_t)
                                     + flatbuffers::kFileIdentifierLength;
        const bool IsSizePrefixed = true;
        const bool HasIdentifier = HeaderSize >= IdentifierEnd
                                   && flatbuffers::BufferHasIdentifier(Bytes.data(),
                                                                       fbs::HeaderIdentifier(),
                                                                       IsSizePrefixed);
        if (!HasIdentifier)
        {
            throw std::runtime_error("The file is not a pds entity file");
        }

        // Check that every offset in the header stays inside the header
        flatbuffers::Verifier Verifier(Bytes.data(), HeaderSize);
        if (!Verifier.VerifySizePrefixedBuffer<fbs::Header>(fbs::HeaderIdentifier()))
        {
            ThrowDamaged("the header is not a valid FlatBuffer");
        }

        // The rest of the file can only be read if its format version is known
        const fbs::Header &HeaderTable = *flatbuffers::GetSizePrefixedRoot<fbs::Header>(Bytes.data());
        const uint32_t StoredVersion = HeaderTable.format_version();
        if (StoredVersion != FormatVersion)
        {
            throw std::runtime_error("The entity file has the format version "
                                     + std::to_string(StoredVersion)
                                     + ", but only version "
                                     + std::to_string(FormatVersion)
                                     + " can be read");
        }

        return HeaderTable;
    }

    EntityHeader EntityFile::ReadHeader(const fbs::Header &StoredHeader)
    {
        EntityHeader Result;

        if (StoredHeader.payload_type() != nullptr)
        {
            Result.PayloadType = StoredHeader.payload_type()->str();
        }

        if (StoredHeader.references() != nullptr)
        {
            for (const fbs::Hash *Reference : *StoredHeader.references())
            {
                const auto *Multihash = Reference->multihash();
                if (Multihash == nullptr)
                {
                    ThrowDamaged("a reference has no hash");
                }
                Result.References.push_back(Hash::FromMultihash({ Multihash->data(), Multihash->size() }));
            }
        }

        Result.ItemIdCounter = StoredHeader.item_id_counter();
        return Result;
    }

    EntityFile EntityFile::Parse(std::span<const uint8_t> FileBytes)
    {
        // The header comes first
        const fbs::Header &HeaderTable = VerifyHeader(FileBytes);
        const size_t HeaderSize = ReadHeaderSize(FileBytes);

        // Then zero padding up to the payload
        const size_t PayloadOffset = HeaderSize + CountPaddingBytes(HeaderSize);
        if (PayloadOffset >= FileBytes.size())
        {
            ThrowDamaged("it has no payload");
        }

        // The padding must be zero, so that equal entities have equal bytes
        auto Padding = FileBytes.subspan(HeaderSize, PayloadOffset - HeaderSize);
        auto IsZero = [](uint8_t Byte) { return Byte == 0; };
        const bool IsPaddingZero = std::all_of(Padding.begin(), Padding.end(), IsZero);
        if (!IsPaddingZero)
        {
            ThrowDamaged("the padding is not zero");
        }

        return EntityFile(HeaderTable, PayloadOffset, FileBytes.subspan(PayloadOffset));
    }

    EntityFile::EntityFile(const fbs::Header &HeaderTable,
                           size_t PayloadOffset,
                           std::span<const uint8_t> Payload)
        : HeaderTable(&HeaderTable)
        , PayloadOffsetValue(PayloadOffset)
        , PayloadBytes(Payload)
    {
    }

    const fbs::Header &EntityFile::Header() const
    {
        return *HeaderTable;
    }

    size_t EntityFile::PayloadOffset() const
    {
        return PayloadOffsetValue;
    }

    std::span<const uint8_t> EntityFile::Payload() const
    {
        return PayloadBytes;
    }
}
