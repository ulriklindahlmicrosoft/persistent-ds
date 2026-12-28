#pragma once

#include "pds/Hash.h"

#include "pds/header_generated.h"

#include <cstddef>
#include <cstdint>
#include <span>
#include <string>
#include <string_view>
#include <vector>

namespace pds
{
    /// @brief The header of an entity file, copied out of the file.
    struct EntityHeader
    {
        std::string PayloadType;
        std::vector<Hash> References;
        uint64_t ItemIdCounter = 0;
    };

    /// @brief The two parts of an entity file: the header and the payload.
    /// @details Layout: [ size-prefixed header ][ zero padding ][ payload, to the end of the file ].
    ///          The payload starts at a multiple of PayloadAlignment.
    class EntityFile
    {
    public:
        /// @brief The payload starts at a multiple of this, the largest FlatBuffers alignment.
        static constexpr size_t PayloadAlignment = 32;

        /// @brief The pds storage format version that is written, and the only one that is read.
        static constexpr uint32_t FormatVersion = 1;

        /// @brief Builds the header FlatBuffer, size-prefixed.
        /// @param References Hashes of the referenced entities. They are sorted, and duplicates
        ///                   removed, so the same references always give the same bytes.
        static flatbuffers::DetachedBuffer BuildHeader(std::string_view PayloadType,
                                                       std::vector<Hash> References,
                                                       uint64_t ItemIdCounter);

        /// @brief Returns the number of zero bytes between a header of this size and the payload.
        static size_t CountPaddingBytes(size_t HeaderSize);

        /// @brief Checks the header at the start of the bytes, and returns it.
        /// @details Only the header is read. Throws std::runtime_error if it is not a pds entity
        ///          file, if it is damaged, or if it has another format version than FormatVersion.
        static const fbs::Header &VerifyHeader(std::span<const uint8_t> Bytes);

        /// @brief Returns the size of the header, size prefix included.
        /// @details Throws std::runtime_error if the bytes are too short for a size prefix.
        static size_t ReadHeaderSize(std::span<const uint8_t> Bytes);

        /// @brief Copies a header out of the file.
        static EntityHeader ReadHeader(const fbs::Header &StoredHeader);

        /// @brief Splits a whole entity file into its parts, and checks the header and padding.
        /// @details Throws std::runtime_error if the file is damaged.
        static EntityFile Parse(std::span<const uint8_t> FileBytes);

        /// @brief Returns the header.
        const fbs::Header &Header() const;

        /// @brief Returns the position of the payload in the file.
        size_t PayloadOffset() const;

        /// @brief Returns the payload bytes.
        std::span<const uint8_t> Payload() const;

    private:
        EntityFile(const fbs::Header &HeaderTable, size_t PayloadOffset, std::span<const uint8_t> Payload);

        const fbs::Header *HeaderTable = nullptr;
        size_t PayloadOffsetValue = 0;
        std::span<const uint8_t> PayloadBytes;
    };
}
