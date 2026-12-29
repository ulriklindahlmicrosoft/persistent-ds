# pds: Persistent Data Storage

> Status: stub. This document will grow with the project.

## Overview

pds is a code generator and runtime library for building persistent data stores, based on
FlatBuffers. Users describe their entities and items in `.pds` schemas. pds turns these into a
library that can read and write the entities, and store them in a persistent store.

The first implementation is written in C++.

## Terms

pds uses the terms of its predecessor, [persistent-ds](https://github.com/Cooolrik/persistent-ds-old).

| Term | Meaning |
|------|---------|
| **Entity** | The top-level item, together with all the items it owns, stored as one file. It is the only thing that can be reached from outside, and is referenced by its hash. Once written it is locked: it can never change. Entities it references through an `EntityRef` are not part of it. |
| **Item** | Any object inside an entity, owned by the entity or by another item in it. It is referenced by an `ItemRef`, which is local to its entity. |
| **`ItemRef`** | An opaque value that identifies an item within its entity: its item id. |
| **`EntityRef`** | The hash of another entity. The hash covers the whole entity, including all its items. |
| **Ref** | A mutable, named pointer to an entity, like a Git branch. |
| **Element type** | A single value defined by pds, for example `I32`, `FVec3`, `String` or `ItemRef`. |
| **Container type** | How many elements a field holds: one, an optional one, a vector or an indexed vector. |
| **Value type** | An element type in a container type, for example a `Vector` of `FVec3`. |

## Parts

- **Generator (`pdsc`):** a program that reads the user's schemas, and writes a self-contained
  library with one folder per output language:
  - **`fbs/`:** the full set of FlatBuffers schemas: the header of every entity file, and the user's
    types in their FlatBuffers form. With these, any FlatBuffers implementation, such as `flatc`,
    can read pds files without pds.
  - **`cpp/`:** a CMake project that builds one library: the code that `flatc` generates from the
    `.fbs` files, the pds code of each entity (entity references, item ids, envelope handling,
    hashing, and reading and writing through a store), and a copy of the pds runtime library. It
    needs no Python, no `flatc` and nothing from the pds repository. It builds on its own with
    `cmake -S cpp -B build`, and can be added to another project with `add_subdirectory()`.
  - **Later:** one folder each for Python, C# and Rust.

  Users write their schemas in the pds schema language, in `.pds` files (see Schema input).

  The generator is written in Python, in `src/pdsc/`:
  - **Status:** `pdsc` supports entities in one namespace, with fields of one `String`. Anything
    else in a schema stops with an error that says it is not supported yet. Each new feature is
    added together with an example in `examples/`.
  - **Steps:** `parser.py` parses a schema, `model.py` reads it into a model that does not depend
    on any language, and one module per output language lists the files of its folder: `fbs.py`
    and `cpp.py`. Each file is either written from a template, or copied unchanged from `src/`.
    `generator.py` writes the files and runs `flatc`. Every check runs before the first file is
    written, so schemas with an error write nothing.
  - **Command line:** with `src/` on the Python path,

    ```
    python -m pdsc --library <name> --output <directory> [--language <language>]...
                   [--flatc <flatc>] [--tests] <schema.pds>...
    ```

    All schemas go into one library, named `<name>`. `--language fbs` or `--language cpp` writes
    only that folder; without it, every language is written. Without `--flatc`, the C++ project is
    not complete. `flatc` reads the `.fbs` files from a temporary folder, so the C++ project does
    not need the `fbs/` folder. `--tests` also writes GoogleTest tests of the C++ library (see
    Generated tests).
  - **Output:**

    ```
    <output>/
    ├── fbs/
    │   ├── pds/header.fbs                  copied from src/fbs/header.fbs
    │   └── <schema>.fbs
    └── cpp/
        ├── CMakeLists.txt                  the project: the library <name>, and the pds runtime
        ├── cmake/PdsDependencies.cmake     copied from src/cpp/cmake/
        ├── pds/                            copied from src/cpp/pds/, and header_generated.h
        ├── <schema>_generated.h            written by flatc
        ├── <namespace>/<Entity>.h, .cpp    the classes X, XEdit and XView of one entity
        ├── <namespace>_packing/<Entity>Packing.h, .cpp
        │                                   the Pack() function of one entity
        └── tests/                          with --tests:
            ├── StoreTest.h                 copied from src/cpp/tests/
            └── <namespace>/<Entity>Test.cpp
                                            the GoogleTest tests of one entity
    ```

    - **One pair of files per entity:** `<Entity>.h` holds `X`, `XEdit` and `XView`, which are
      always used together. Code includes only the entities it uses.
    - **Packing apart:** packing writes FlatBuffers, the storage format, so it is kept apart from
      the classes that users read and edit, in a folder next to the namespace folder:
      `minimal/Named.h` and `minimal_packing/NamedPacking.h`. The parts of the namespace are
      folders, so `game.world` gives `game/world/` and `game/world_packing/`.
    - **Includes:** `<>` for files found through the include directories, for example
      `<minimal/Named.h>` and `<pds/Entity.h>`, and `""` only for a file in the same folder.
    - **Changed files only:** a file is only written when its contents change, so running `pdsc`
      again only rebuilds what changed. Written files always have `\n` line endings.
    - **Old files:** each language folder has a list of the files `pdsc` wrote, `.pdsc_files`.
      `pdsc` removes the files on it that it no longer writes, for example after an entity is
      renamed. Files that `pdsc` did not write, such as a build folder, are never touched.
  - **Unchanging code:** the pds runtime in `src/cpp/pds/` and the header schema in `src/fbs/` are
    normal source files. `pdsc` reads them and copies them into each library.
  - **Python 3.10 or newer.** `pds_add_library()` runs `pdsc` when CMake configures, so the code
    is generated on every build machine. Code generated ahead of time is planned for later (see
    Later).
  - **Lark** parses `.pds` files, with its LALR parser. The grammar is
    [src/pdsc/pds.lark](../src/pdsc/pds.lark), the one source of truth for the syntax.
  - **Jinja2**, with **MarkupSafe**, writes the `.fbs` files and the code, from one template folder
    per language.
  - **The standard library** does the rest: `argparse`, `dataclasses`, `pathlib`, and
    `subprocess` to run `flatc`.
  - **`flatc`** is built once by `cmake/Pds.cmake` from the downloaded FlatBuffers source, when
    CMake configures for the first time, because `pdsc` runs it then. Configure with
    `-DPDS_FLATC_EXECUTABLE=<path to flatc>` to use an installed `flatc` instead. The `flatbuffers`
    Python package is not needed by `pdsc`, only later by the Python port.
  - **Python virtual environment:** `cmake/Python.cmake` creates `.venv` at the repository root
    when CMake configures, and installs the packages listed in `requirements.txt` at the
    repository root into it with `pip`. The versions are pinned. The packages are installed again
    when that file changes. It is the only Python environment of the project: builds, tests and
    editors all use it.
  - **Existing environment:** configure with `-DPDS_PYTHON_EXECUTABLE=<path to python>` to use an
    existing environment instead, for example a virtual environment or a conda environment made
    elsewhere. Then no `.venv` is created and nothing is installed. CMake only checks that it is
    Python 3.10 or newer, and that Lark and Jinja2 can be imported, and pytest when
    `PDS_BUILD_TESTS` is on.
  - **Tests:** pytest, also listed in `requirements.txt`. The tests are in `src/pdsc/tests/`, and
    `ctest` runs them when `PDS_BUILD_TESTS` is on.
- **Runtime library:** the code shared by all generated libraries: hashes, the envelope, the storage
  backend interface, the included backends and the built-in item types. The C++ runtime is in
  `src/cpp/pds/`. It has what the generated code uses so far: hashes, the entity file with its
  header, the folder store, and validation.
  - **A copy in every library:** `pdsc` copies the runtime into the `cpp/` folder of each library,
    as the CMake target `pds::pds`. The first library that is added to a build defines the target,
    and the others use it, so the runtime is only built once.
  - **Dependencies:** FlatBuffers, and xxHash or BLAKE3 for the hashes, chosen with the options
    `PDS_WITH_XXHASH` and `PDS_WITH_BLAKE3`. `cmake/PdsDependencies.cmake` in the project uses
    them when they already exist as CMake targets, and otherwise downloads them at their pinned
    releases. Pinned versions matter: the bytes that the FlatBuffers builder writes, and so the
    hashes of the entities, must be the same in every build.
- **CMake function:** `pds_add_library()`, in `cmake/Pds.cmake`, runs `pdsc` and adds the `cpp/`
  folder of the library it writes with `add_subdirectory()`. For example:

  ```cmake
  pds_add_library(game SCHEMAS game.pds)
  target_link_libraries(mygame PRIVATE game)
  ```

  - **`OUTPUT_DIRECTORY`:** where `pdsc` writes. The default is `<target>_generated` in the build
    folder. The examples write into their own `generated` folder instead.
  - **`TESTS`:** `pdsc` also writes the tests of the entities, and they are built as
    `<target>_tests` when `PDS_BUILD_TESTS` is on.
  - **When `pdsc` runs:** when CMake configures, so the `CMakeLists.txt` of the library exists
    before `add_subdirectory()`. CMake configures again by itself when a schema, `pdsc` or the
    code in `src/cpp/pds/` and `src/fbs/` changes.

- **Generated tests:** with `pdsc --tests`, or `TESTS` in `pds_add_library()`, the C++ project
  also has GoogleTest tests of each entity, made from its schema:
  - a written entity, with a test value in every field, is read back in place with the same values
  - an empty entity can be written and read back
  - the fields that must be stored are stored
  - an unchanged copy gives the same hash, and changing any one field gives a new hash
  - `XView` reads both the editable and the locked entity

  The test values of each field type come from `cpp.py`, like the rest of the C++ code. The tests
  are built as `<library>_tests`, and CTest runs them, when `PDS_BUILD_TESTS` is on: by default
  when the project is built on its own. A project that adds it with `add_subdirectory()` sets
  `PDS_BUILD_TESTS` and calls `enable_testing()` itself. `cmake/PdsDependencies.cmake` downloads
  GoogleTest only when the tests are built.

## Design

pds is a content-addressed store of entities. The data is stored as FlatBuffers.

### Entities and items

- **Schemas:** every entity and item is described in a `.pds` schema, and stored as a FlatBuffers
  table defined in the `.fbs` schema that `pdsc` generates.
- **Building blocks:** all data containers are defined by pds, so the system stays compact and
  well defined. Users build their items and entities from these building blocks, and do not define
  their own element or container types:

  | Level | What it is | Defined by |
  |-------|------------|------------|
  | Element type | A single value: a number, a vector, a matrix, an id, a hash or a string (54 types) | pds |
  | Container type | One, an optional one, a vector, or an indexed vector, each optional or not (6 types) | pds |
  | Value type | An element type in a container type (54 x 6 = 324 types) | pds |
  | Built-in item type | `ItemTable`, `DirectedGraph`, `BidirectionalMap`, `IndexedVector`, `Varying`, `OpaqueBinaryBlob` | pds |
  | Item | A table of fields, each a value type, a built-in item type or another item | User |
  | Entity | The top-level item, with all the items it owns, stored as one file | User |

  See [Value types](types/ValueTypes.md) for the full lists.
- **Versioning:** forward and backward compatibility follow the FlatBuffers schema evolution rules
  only. pds has no upgrade code that converts old entities.
- **One entity per file:** each stored file holds one entity. An entity contains items: vectors,
  maps, sets and nested objects, like a C++ class with `std::vector` and `std::map` members. The
  entity is the unit that is hashed, stored and referenced.
- **Item references:** an item is referenced by an `ItemRef`: an opaque 64-bit item id, local to
  its entity. Ids are never reused, and sort in a fixed, pseudo-random order. The entity stores
  its item id counter, so an edit copy continues from it. See [ItemRef](types/ItemRef.md).
- **Built-in item types:** ready-made items that can be used in any entity. They are read in place
  from the mapping. How they are stored with FlatBuffers is not decided yet.

  | Type | Description |
  |------|-------------|
  | [`DirectedGraph`](types/DirectedGraph.md) | Directed graph of edges between keys. Flags: `acyclic` (a DAG), `rooted` (all nodes can be reached from a list of roots), `single_root` |
  | [`ItemTable`](types/ItemTable.md) | Unordered map from a key, for example an item id, to an item or a built-in item type, for example named texture coordinate sets. Flags: `zero_keys` (allow a zero key), `null_entities` (allow empty items) |
  | [`BidirectionalMap`](types/BidirectionalMap.md) | Map that can be searched in both directions, from key to value and from value to key |
  | [`IndexedVector`](types/IndexedVector.md) | Vector of values, plus a vector of indices into it |
  | [`Varying`](types/Varying.md) | A value of any value type, chosen at run time, for user data and blind data |
  | [`OpaqueBinaryBlob`](types/OpaqueBinaryBlob.md) | Bytes stored exactly as given, for data that must not be changed, such as a JPEG file |
- **Schema input:** users write their schemas in the pds schema language, in `.pds` files. The
  syntax is close to `.fbs`, but pds concepts are written directly:

  ```pds
  namespace geometry;

  /// A triangle mesh.
  entity Mesh
  {
      name: String;
      description: OptionalValue<String>;
      positions: IdxVector<FVec3> (size: vertex_count);
      custom: Varying;
  }
  ```

  - **Keywords:** `entity` for the top-level item that is stored as one file, and `item` for the
    other tables. Users cannot define their own structs (see Later).
  - **Field names:** snake_case, as in `.fbs` files. The generated code converts them to the style
    of each language, for example `tex_coords` becomes `TexCoords()` in the C++ pds classes.
  - **Parser:** `pdsc` has its own parser. It passes on what FlatBuffers offers to the generated
    `.fbs` files: namespaces, includes, default values, deprecated fields and doc comments.
  - **Why not `.fbs` with attributes:** FlatBuffers has no generics, so value types and templates
    would be written as attributes, for example `positions: FVec3 (pds_container: "IdxVector");`.
    Users could also write FlatBuffers features that pds does not allow, such as their own unions.
  - **Schema evolution:** the generated `.fbs` files define the stored format. Schema evolution is
    checked by comparing them with the previous version, using `flatc --conform`.
  - **Reference:** the full language is described in [The pds schema language](language/index.md),
    with its grammar in [src/pdsc/pds.lark](../src/pdsc/pds.lark).
- **Composite tables:** `pdsc` generates one FlatBuffers table for each set of parameters that a
  built-in item type is used with, like a C++ compiler instantiating a template. The table is named
  after the template and its parameters, in their standard names, joined by `_`: for example
  `DirectedGraph_ItemRef` for a `DirectedGraph` of `ItemRef`. Standard names never contain `_`, so
  it always separates names. Each template has a fixed number of parameters, so nested templates
  can be read in order: `ItemTable_String_IndexedVector_FVec3` is an `ItemTable` from `String` to
  an `IndexedVector` of `FVec3`. The same parameters always give the same name, in every schema and
  every language.
- **Data structure documents:** each planned data structure has its own document:

  | Document | Contents |
  |----------|----------|
  | [Value types](types/ValueTypes.md) | All element types, container types, and their combinations |
  | [ItemRef](types/ItemRef.md) | Opaque item id, and how ids are created |
  | [EntityRef](types/EntityRef.md) | Reference to another entity |
  | [Envelope](types/Envelope.md) | Wrapper around every stored entity |
  | [ItemTable](types/ItemTable.md) | Unordered map from key to item |
  | [DirectedGraph](types/DirectedGraph.md) | Directed graph, optionally a DAG |
  | [BidirectionalMap](types/BidirectionalMap.md) | One-to-one map, searchable in both directions |
  | [IndexedVector](types/IndexedVector.md) | Vector of values, plus indices into it |
  | [Varying](types/Varying.md) | Value of any value type, chosen at run time |
  | [OpaqueBinaryBlob](types/OpaqueBinaryBlob.md) | Bytes stored exactly as given |

### Writing and reading

- **Writing:** users fill in an edit class (see API), with members such as `std::vector`,
  `std::string` and the edit classes of the built-in item types. pds validates the entity, and then
  packs it into a buffer itself, with fixed builder settings. The same input then gives the same
  bytes and the same hash. Equal values written in a different way can still give different bytes,
  so deduplication is only certain for identical bytes.
- **Built in memory:** an entity is packed completely in memory, then hashed and written to disk.
  FlatBuffers cannot stream a buffer while building it, and building in memory keeps the result
  the same on every platform. The memory needed is set by the size of one entity, so large data is
  sliced into separate entities (see Store).
- **Validation:** an entity is checked before it is written, for example that a graph has no
  cycles, or that every key in one table also exists in another table. An entity that fails is not
  written.
- **Memory mapping:** entities are never read into memory or parsed. A file is memory mapped, and
  the generated code reads the FlatBuffer directly from the mapping. Only the pages that are used
  are loaded.
- **Size limit:** files use 32-bit FlatBuffers offsets, so one entity is at most 2 GB. 64-bit
  offsets are not used, because not all FlatBuffers languages support them, for example Python.

### API

`pdsc` generates three classes for each entity and item table `X` in a schema, and the built-in
item types follow the same pattern:

| Class | What it is | Used for |
|-------|------------|----------|
| `X` | Read-only. Reads a locked entity in place, from the memory mapped file. | Almost all reading code |
| `XEdit` | Editable. Owns its data and its items. | Creating new entities, and editing copies of locked ones |
| `XView` | Read-only. Reads either an `X` or an `XEdit`, chosen at run time. | Functions that must accept both |

| Built-in item type | Read-only | Editable | Either |
|--------------------|-----------|----------|--------|
| ItemTable | `pds::ItemTable` | `pds::ItemTableEdit` | `pds::ItemTableView` |
| DirectedGraph | `pds::DirectedGraph` | `pds::DirectedGraphEdit` | `pds::DirectedGraphView` |
| IndexedVector | `pds::IndexedVector` | `pds::IndexedVectorEdit` | `pds::IndexedVectorView` |

```cpp
pds::Entity<scene::SceneLayer> Loaded = Store.Read<scene::SceneLayer>(LayerHash);
scene::SceneLayer Layer = Loaded.Root();                 // read-only, read in place
std::string_view Name = Layer.Nodes().Find(Id)->Name();

scene::SceneLayerEdit Edited(Loaded);                    // editable copy
Edited.Nodes().Insert(Edited.CreateItemRef()).SetName("Hand");
pds::Hash NewHash = Store.Write(Edited);                 // validate, pack, hash and store

int CountNodes(scene::SceneLayerView Layer);             // accepts both
CountNodes(Layer);
CountNodes(Edited);
```

- **Read-only class `X`:** a small value type that points into the memory mapped file. All methods
  are `const`, and reading allocates nothing. Most code only uses these classes.
- **Edit class `XEdit`:** has the same getters as `X`, plus setters such as `SetName()`, and
  non-const access to its items and built-in item types. It never adds read methods that `X` does
  not have. Items are owned through `std::unique_ptr`, so they keep their address while the entity
  changes. Edit classes of entities and of items with `std::unique_ptr` can be moved, not copied.
- **View class `XView`:** has the same getters as `X`, and returns views of its items. It is not a
  template: it chooses at run time whether it reads an `X` or an `XEdit`, with one branch per read.
  Reading functions can therefore be normal functions, which can live in `.cpp` files or be
  exported from a DLL. No virtual functions are used. `X` and `XEdit` convert to `XView`
  implicitly; a view of a temporary `XEdit` cannot be made, because it would point to freed memory.
- **When to use which:** take `X` in code that reads stored entities, `XEdit` in code that builds or
  changes them, and `XView` only in code that must accept both.
- **Values returned:** element types such as `float`, `fvec3`, `item_ref` and `entity_ref`,
  `std::string_view`, `std::span<const T>`, and the read-only, edit or view class of nested items
  and built-in item types, matching the class they are read from. A locked `entity_ref` looks up
  its hash in the header, so all three return the same hash.
- **Copying for editing:** an entity edit class is created empty, or from a locked entity handle:
  `XEdit(const pds::Entity<X> &)`. The handle also gives the item id counter, so new ids continue
  from it. Item and built-in edit classes are created from a view: `XEdit(XView)`.
- **Naming:** every element type and container type has a standard name in PascalCase, shared by
  all languages and used in schemas: `Float`, `FVec3`, `ItemRef`, `OptionalValue`, `IdxVector`.
  Each language implements them in its own style:
  - **C++:** lower case snake_case, like the C++ standard library: `float`, `fvec3`, `item_ref`,
    `optional_value`, `idx_vector`. `Bool`, `Float` and `Double` are the built-in `bool`, `float`
    and `double`, and `String` is `std::string`.
  - **Other languages:** may use the standard names, for example `Float` and `FVec3`.
  - **Classes**, such as `DirectedGraph`, `ItemTable` and `SceneLayerEdit`, are PascalCase in every
    language.
- **Built-in item types in C++:** templates over their parameters and their composite table (see
  Composite tables), for example
  `pds::DirectedGraph<pds::item_ref, pds::fbs::DirectedGraph_ItemRef>`. The generated code gives
  each one a short name for its three classes, for example `NodeGraph`, `NodeGraphEdit` and
  `NodeGraphView`, so users do not write the template arguments.
- **Entity type information:** the read-only class `X` also holds what pds needs to store the
  entity: its type name, and `X::Validate()`, which checks an `XView`.
- **Packing:** free functions `Pack(Builder, const XEdit &)` pack an edit class into a FlatBuffer.
  They are in their own headers: `pds/packing.h` for the built-in item types, and a generated
  `<namespace>_packing/<Entity>Packing.h` for each entity and item. Code that only reads never
  includes them, so the read-only headers stay small and quick to compile. `Store.Write()` and
  `ItemTable` find the right `Pack()` by argument-dependent lookup.
- **Names that pds reserves:** a schema cannot have a table named `XEdit` or `XView` when it has a
  table `X`. The tables that `flatc` generates stay in the nested namespace `fbs`, so they do not
  collide with the pds classes.
- **Locked entities:** a locked entity is one flat buffer: the memory mapped file. Items are linked
  by offsets inside it, not by pointers.
- **Entity handle:** the store returns an entity handle, for example `pds::Entity<Player>`, when an
  entity is loaded. It keeps the memory mapping open, knows the entity's hash, and returns the
  read-only root with `Root()`. Read-only classes do not own data, so they are valid while their
  handle exists.
- **Writing:** `Store.Write(Edit)` validates, packs, hashes and stores an edit class as a new locked
  entity. The code that calls it includes the entity's packing header.
- **Other languages:** the same three classes are generated, with names in each language's style:

  | Language | `X` | `XEdit` | `XView` |
  |----------|-----|---------|---------|
  | C# | `readonly struct` | Class | `readonly struct` with a run-time branch, no interface |
  | Rust | `struct X<'a>` | Struct | `enum XView<'a>` with a read-only and an edit case |
  | Python | Class | Class | Not needed: `X` and `XEdit` have the same read methods |

### Envelope

- **File layout:** an entity file holds a size-prefixed header FlatBuffer, zero padding up to a
  multiple of 32 bytes, and then the payload FlatBuffer: the entity itself. The payload is not
  nested inside the header, so writing does not copy it into a second buffer. See
  [Envelope](types/Envelope.md).
- **File identifier:** bytes 8 to 11 of every entity file are `PDSE`, the FlatBuffers file
  identifier of the header, so a pds entity file can be detected from its first 12 bytes.
- **Header:** the pds format version, the type name of the entity, the hashes of all entities it
  references, and its item id counter.
- **Format version:** covers the pds-defined layout that FlatBuffers schema evolution cannot
  change, such as struct alignment and the order of the `Varying` union. Readers reject versions
  they do not know.
- **Payload type:** the header stores the fully qualified type name of the entity from the
  schema, for example `game.Player`. It stays the same when the schema evolves.
- **Entity references in the payload:** fields store an index into the header hash list. The header
  is the only place that holds hashes, so the graph of entities can be built from headers alone.

### Hashes

- **What is hashed:** the whole entity file: header, padding and payload. The entity references in
  the header are therefore protected too, and the hash covers the entity and all its items.
- **Format:** hashes use the [multihash](https://github.com/multiformats/multihash) format, so every
  hash names its own algorithm:
  - **Stored form:** binary: the algorithm code, the digest length and the digest. The code and
    length are unsigned varints.
  - **Text form:** for logs and tools: `<algorithm name>:<digest in lower case hex>`, in the style of
    [OCI digests](https://github.com/opencontainers/image-spec/blob/main/descriptor.md#digests),
    for example `blake3:6437b3ac…`.
- **Algorithms:** each algorithm can be built in or left out with a CMake option. At least one must
  be built in. The algorithm for new entities is chosen at run time, from the ones built in.

  | CMake option (default ON) | Name | Multihash code | Digest length |
  |---------------------------|------|----------------|---------------|
  | `PDS_WITH_XXHASH` | `xxh3-128` | `0xb3e4` | 16 bytes |
  | `PDS_WITH_BLAKE3` | `blake3` | `0x1e` | 32 bytes |

- **xxh3-128 code:** `0xb3e4` is a draft multicodec entry, and is not in the multihash group of the
  table. pds uses it anyway.
- **Security:** xxHash is fast but not a cryptographic hash. Someone who can write entities could
  create two entities with the same hash. Use `blake3` when writers are not trusted.
- **When hashes are checked:** when an entity is written. Reads trust the store and do not check
  the hash, because checking reads every byte and so undoes the benefit of memory mapping. A
  separate check step can check every entity in a store.
- **Unknown algorithm:** checking an entity whose hash uses an algorithm that is not built in fails
  with a clear error. The caller can ask to skip such entities.

### Store

- **Entity graph:** an entity can only reference entities that are already written, so the
  references never form a loop. The runtime library can walk the graph using the headers only.
- **Slicing large data:** large data, such as the vertices of a mesh, is stored in its own entity,
  and referenced by hash. Changing other parts, such as the mesh's material, only rewrites the small
  entity. The new version references the same large entity, which is not read or written again.
  Entities with equal data have the same hash, so they are stored once.
- **Refs:** a small set of mutable, named pointers to entities, so the latest version of something
  can be found. They work like Git branches.
- **Removing entities:** an explicit collect step keeps every entity that can be reached from a
  ref, and removes the rest. It works like `git gc`.
- **Graph walks read headers only:** this is a requirement, because graph walks and the collect
  step must stay fast for large stores:
  - The header lists every entity that the entity references. pds builds this list itself, and
    validation checks that every reference in the payload points into it.
  - The header is first in the file, and its size prefix tells how many bytes to read. The payload
    is never read.
  - The header schema belongs to pds, so graph walks and the collect step work without the
    generated code of the entity types.
- **Storage backend:** the runtime library defines one interface to get, put and check entities,
  read and set refs, and list entities. Get returns a read-only view of the entity's bytes, not a
  copy. pds includes an in-memory backend and a folder backend. Users can write their own backend.
- **Folder backend:** one file per entity, named by its hash, and memory mapped when read.

### Later

- A HAMT (hash array mapped trie) spread over many entities, for very large maps that change often.
  A change would then write only the changed entities, and reuse the rest.
- Ready-made entity types for large data, for example a vector entity of `T` and a blob entity.
  Users then do not need to declare their own entity for every large array they slice out.
- Partial unpacking: copy only the items that are changed into edit classes, and keep the rest as
  read-only classes.
- `pds dump`: a command that prints an entity file as JSON, for reading and debugging:
  - It splits the file into header and payload, and checks the file identifier, the format
    version and both buffers.
  - It finds the payload schema from the payload type in the header.
  - It prints one JSON document with a `header` part and a `payload` part.
  - It uses the FlatBuffers JSON output with the schema, so it needs no new dependency.
  - It only reads. Turning JSON back into an entity would mean building the header and hash
    again, so it is not part of `dump`.
  - JSON only, no BSON: FlatBuffers has no BSON support, so BSON would need a new dependency
    and gives no advantage for reading the data.
- User structs: fixed-size types that users define in `.pds` files, for interleaved data such as
  a `Vertex` with a position, a normal and a texture coordinate. They would be user-defined element
  types, so they could be used in every container type, for example `Vector<Vertex>`.
  - **Generated C++:** one plain type with public fields, used for reading, editing and views.
    It is read in place by a cast, like `fvec3`, and packed by copying its bytes. A vector of them
    is a `std::span<const Vertex>`, and in Python a NumPy structured array, both without a copy.
  - **Fields:** only fixed-size values: scalars, the pds structs and other user structs. No
    strings, vectors, optional values, `Varying` or items.
  - **Caveats:**
    - **No schema evolution:** a struct can never change after its first release. Adding a field
      changes its size, and breaks every stored file. A change needs a new struct type.
    - **Building blocks:** they break the rule that users do not define their own element types.
    - **`Varying`:** cannot hold user structs, because its union only lists the pds element types.
    - **Entity references:** an `EntityRef` inside a struct means pds must search structs for
      references when it builds the header.
  - **Until then:** store one vector per component, as `Mesh` does with `positions` and `normals`.
    Adding user structs later does not break existing `.pds` files.
- Owner tags for item ids: an option, for example in debug builds, that rejects every `ItemRef`
  from another entity before packing. See [ItemRef](types/ItemRef.md).
- Code generated ahead of time: `pdsc` writes the `.fbs` files and the code to an output folder,
  instead of running on every build machine:
  - The folder can be added to a repository or a source code package, so building it needs no
    Python and no `pdsc`.
  - `pds_add_library()` gets a way to use such a folder instead of running `pdsc`.
  - The generated files record the `pdsc` version and a hash of the `.pds` files they come from,
    so code that no longer matches its schemas can be detected.

## Requirements

- CMake 3.30 or newer
- A C++20 compiler
- Python 3.10 or newer, with the `venv` module and `pip`, for the generator `pdsc`. On Debian and
  Ubuntu, install the `python3-venv` and `python3-pip` packages.
- Internet access for the first configure, which downloads the dependencies

## Dependencies

The dependencies are downloaded by `cmake/Dependencies.cmake`. FlatBuffers, xxHash and BLAKE3 are
pinned in `src/cpp/cmake/PdsDependencies.cmake`, which `pdsc` also copies into every C++ project
it generates, so the versions are the same everywhere:

| Dependency | Used for |
|------------|----------|
| [GoogleTest](https://github.com/google/googletest) | Tests of the C++ code, and the tests that `pdsc` generates, when `PDS_BUILD_TESTS` is on |
| [FlatBuffers](https://github.com/google/flatbuffers) | Serializing stored data |
| [xxHash](https://github.com/Cyan4973/xxHash) | `xxh3-128` hashes, when `PDS_WITH_XXHASH` is on |
| [BLAKE3](https://github.com/BLAKE3-team/BLAKE3) | `blake3` hashes, when `PDS_WITH_BLAKE3` is on |

A hash library is only downloaded when its option is on.

The Python packages are listed in `requirements.txt`, and installed by `cmake/Python.cmake` into
the virtual environment `.venv`:

| Package | Used for |
|---------|----------|
| [Lark](https://github.com/lark-parser/lark) | Parsing `.pds` files |
| [Jinja2](https://github.com/pallets/jinja), with [MarkupSafe](https://github.com/pallets/markupsafe) | Code templates |
| [pytest](https://github.com/pytest-dev/pytest) | Tests of `pdsc` |

## Building

```
cmake -S . -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
```

To leave out a hash library, configure with `-DPDS_WITH_XXHASH=OFF` or `-DPDS_WITH_BLAKE3=OFF`.

`ctest` runs all tests: the GoogleTest tests that `pdsc` generates for the examples, which also
build and test the C++ runtime, a build of the generated C++ project of each example on its own,
and the pytest tests of `pdsc`. To run only the `pdsc` tests, run pytest from `src/pdsc`, for
example `../../.venv/bin/python -m pytest`. Configure with `-DPDS_BUILD_TESTS=OFF` to leave out
the tests.

The build writes the generated library of each example into `examples/<example>/generated/`, which
is ignored by git. Configure with `-DPDS_BUILD_EXAMPLES=OFF` to leave out the examples.

The first configure builds `flatc` for `pdsc`, in `build/pds_flatc/`. Configure with
`-DPDS_FLATC_EXECUTABLE=<path to flatc>` to use an installed `flatc` instead.

To use an existing Python environment instead of `.venv`, configure with
`-DPDS_PYTHON_EXECUTABLE=<path to python>`. The packages in `requirements.txt` must already be
installed in it. pytest is only needed when the tests are on.

## Repository layout

| Folder | Contents |
|--------|----------|
| `cmake/` | CMake support files, including `pds_add_library()` in `Pds.cmake` |
| `docs/` | Documentation |
| `docs/language/` | Documentation of the pds schema language |
| `docs/types/` | One document per planned data structure |
| `examples/` | Example `.pds` schemas, one folder each with a test. The build writes the generated code into each folder. |
| `src/` | Source files, one folder per language, and the generator |
| `src/cpp/` | C++ code that `pdsc` copies into the libraries it generates |
| `src/cpp/cmake/` | `PdsDependencies.cmake`: the pinned dependencies of every generated C++ project |
| `src/cpp/pds/` | The C++ runtime library, which `pdsc` copies into each library it generates |
| `src/fbs/` | The header schema of entity files, which `pdsc` copies into each library |
| `src/pdsc/` | The generator `pdsc`, in Python, with its grammar `pds.lark` |
| `src/pdsc/templates/` | The Jinja2 templates of `pdsc`, one folder per output language |
| `src/pdsc/tests/` | Tests of `pdsc`, run with pytest |
