#pragma once

// Forward declarations of every class, template and enum of the pds runtime library.
// Include this in headers that only name a type, and include the type's own header where its
// members are used.

namespace pds
{
    // ---- Hashes ----

    enum class HashAlgorithm;
    class Hash;
    class Hasher;

    // ---- Entity files and stores ----

    class MappedFile;
    struct EntityHeader;
    class EntityFile;

    template<class EntityType>
    class Entity;

    class FolderStore;

    // ---- Validation ----

    class ValidationReport;
    class ValidationError;
}
