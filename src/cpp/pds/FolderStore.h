#pragma once

#include "pds/Entity.h"
#include "pds/EntityFile.h"
#include "pds/Hash.h"
#include "pds/MappedFile.h"
#include "pds/ValidationReport.h"

#include <flatbuffers/flatbuffers.h>

#include <cstdint>
#include <filesystem>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>

namespace pds
{
    /// @brief A store that keeps each entity in its own file, named by its hash.
    /// @details Files are stored as <folder>/<algorithm name>/<digest in hex>.
    class FolderStore
    {
    public:
        /// @brief Opens a store in a folder. The folder is created when the first entity is written.
        /// @param Algorithm The hash algorithm for new entities.
        explicit FolderStore(std::filesystem::path Folder,
                             HashAlgorithm Algorithm = GetDefaultHashAlgorithm());

        /// @brief Validates, packs and writes an editable entity, and returns its hash.
        /// @details Throws ValidationError if the entity is not valid. If an entity with the same
        ///          hash is already stored, nothing is written. The caller must include the packing
        ///          header of the entity, <namespace>/<schema>_packing.h, which declares its
        ///          Pack() function.
        /// @tparam EditType The edit class of the entity, <Entity>Edit.
        template<class EditType>
        Hash Write(const EditType &Source)
        {
            using EntityType = typename EditType::ReadOnlyType;

            // Validate through the same view that the check step uses for stored entities
            ValidationReport Report;
            EntityType::Validate(Source, Report);
            Report.ThrowIfInvalid();

            // Pack the payload. The builder settings are fixed, so equal input gives equal bytes.
            flatbuffers::FlatBufferBuilder PayloadBuilder;
            PayloadBuilder.Finish(Pack(PayloadBuilder, Source));

            // Store the item id counter, so an edit copy continues from it
            uint64_t ItemIdCounterValue = 0;
            if constexpr (EntityType::HasItemRefs)
            {
                ItemIdCounterValue = Source.ItemRefs().StoredValue();
            }

            // shortcut: entity references are not supported yet, so the header lists none
            flatbuffers::DetachedBuffer HeaderBuffer =
                EntityFile::BuildHeader(EntityType::TypeName, {}, ItemIdCounterValue);

            return WriteFile({ HeaderBuffer.data(), HeaderBuffer.size() }, PayloadBuilder.GetBufferSpan());
        }

        /// @brief Maps an entity file into memory, and returns the locked entity.
        /// @tparam EntityType The read-only class of the entity, <Entity>.
        /// @details Checks that the file is a valid FlatBuffer of the expected type, so reading it
        ///          cannot go outside the file. Does not check the hash; see VerifyHash().
        template<class EntityType>
        Entity<EntityType> Read(const Hash &EntityHash) const
        {
            auto File = MappedFile::Open(GetFilePath(EntityHash));
            EntityFile Parts = EntityFile::Parse(File->Bytes());
            CheckPayloadType(Parts, EntityType::TypeName);

            // Check that every offset in the payload stays inside the payload
            std::span<const uint8_t> Payload = Parts.Payload();
            flatbuffers::Verifier Verifier(Payload.data(), Payload.size());
            if (!Verifier.VerifyBuffer<typename EntityType::StoredType>(nullptr))
            {
                throw std::runtime_error("The entity " + EntityHash.ToString() + " has a damaged payload");
            }

            const auto *RootTable = flatbuffers::GetRoot<typename EntityType::StoredType>(Payload.data());
            return Entity<EntityType>(File, EntityHash, &Parts.Header(), RootTable);
        }

        /// @brief Reads the header of an entity, without reading its payload.
        /// @details Graph walks and the collect step only need this.
        EntityHeader ReadHeader(const Hash &EntityHash) const;

        /// @brief Computes the hash of an entity file, and returns true if it matches.
        /// @details Reads the whole file. Throws std::invalid_argument if the hash algorithm is not
        ///          built in.
        bool VerifyHash(const Hash &EntityHash) const;

        /// @brief Returns true if an entity with this hash is stored.
        bool Contains(const Hash &EntityHash) const;

        /// @brief Returns the path of the file of an entity.
        std::filesystem::path GetFilePath(const Hash &EntityHash) const;

    private:
        Hash WriteFile(std::span<const uint8_t> HeaderBytes, std::span<const uint8_t> PayloadBytes);

        static void CheckPayloadType(const EntityFile &Parts, std::string_view ExpectedType);

        std::filesystem::path Folder;
        HashAlgorithm Algorithm;
    };
}
