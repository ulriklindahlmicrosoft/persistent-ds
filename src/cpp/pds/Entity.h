#pragma once

#include "pds/EntityFile.h"
#include "pds/Hash.h"
#include "pds/fwd.h"

#include <cstdint>
#include <memory>
#include <utility>

namespace pds
{
    /// @brief A locked entity, read in place from a memory mapped file.
    /// @details The handle keeps the file mapped. The read-only classes from Root() are valid while
    ///          it exists. Copying the handle is cheap.
    /// @tparam EntityType The read-only class of the entity, <Entity>.
    template<class EntityType>
    class Entity
    {
    public:
        /// @brief Returns the hash of the entity.
        const Hash &GetHash() const
        {
            return EntityHash;
        }

        /// @brief Returns the read-only entity.
        EntityType Root() const
        {
            return EntityType(RootTable);
        }

        /// @brief Returns the item id counter stored with the entity.
        uint64_t StoredItemIdCounter() const
        {
            return HeaderTable->item_id_counter();
        }

        /// @brief Returns a copy of the header: type name, references and item id counter.
        EntityHeader Header() const
        {
            return EntityFile::ReadHeader(*HeaderTable);
        }

    private:
        friend class FolderStore;

        Entity(std::shared_ptr<const MappedFile> File,
               Hash EntityHash,
               const fbs::Header *HeaderTable,
               const typename EntityType::StoredType *RootTable)
            : File(std::move(File))
            , EntityHash(std::move(EntityHash))
            , HeaderTable(HeaderTable)
            , RootTable(RootTable)
        {
        }

        std::shared_ptr<const MappedFile> File;
        Hash EntityHash;
        const fbs::Header *HeaderTable = nullptr;
        const typename EntityType::StoredType *RootTable = nullptr;
    };
}
