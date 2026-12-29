# Examples

Example `.pds` schemas, and what the generator `pdsc` writes for them. Each new feature of `pdsc`
gets an example here, or extends one, so the examples show every feature and its output.

## Layout

Each example is a folder with its schema, and a `generated` folder: the self-contained library
that `pdsc` writes, with one folder per output language, and with tests:

```
examples/
├── CMakeLists.txt
└── minimal/
    ├── minimal.pds
    └── generated/
        ├── fbs/          the FlatBuffers schemas, for flatc and other FlatBuffers tools
        └── cpp/          a CMake project: the pds classes, the FlatBuffers code and the runtime
```

- **`fbs/`:** `<schema>.fbs`, and `pds/header.fbs`, the header of every entity file.
- **`cpp/`:** a CMake project that builds on its own, with `cmake -S cpp -B build`:
  - `CMakeLists.txt`: the library, and the pds runtime library
  - `cmake/PdsDependencies.cmake`: downloads FlatBuffers and the hash libraries, unless they exist
  - `pds/`: the pds runtime library, with `header_generated.h`
  - `<schema>_generated.h`, written by `flatc` from the `.fbs` file
  - `<namespace>/<Entity>.h` and `.cpp`: the classes `X`, `XEdit` and `XView` of one entity
  - `<namespace>_packing/<Entity>Packing.h` and `.cpp`: the `Pack()` function of one entity
  - `tests/`: the GoogleTest tests that `pdsc --tests` writes for each entity
  - `.pdsc_files`: the files that `pdsc` wrote, so it can remove the ones it no longer writes
- **Other languages**, such as Python, C# and Rust, get their own folder next to `cpp/` when
  `pdsc` supports them.

The generated files are written by the build, and ignored by git. Do not edit them by hand.

## Building

Configuring pds runs `pdsc` on every example, with `pds_add_library()` in
`examples/CMakeLists.txt`, and writes its `generated` folder. The build then builds the `cpp/`
library of each example, and checks the warnings of the runtime with the first one. `ctest` runs:

- the tests that `pdsc` generates for each example, as `example_<name>_tests`
- `<example>_standalone_build`, which builds the `cpp/` project of each example on its own, and runs
  its generated tests, to check that it is self-contained
- a pytest test of `pdsc`, which checks that every example schema can be generated

## Adding an example

1. Create `examples/<name>/<name>.pds`.
2. Add `pds_add_library(example_<name> ...)` to `examples/CMakeLists.txt`, with
   `OUTPUT_DIRECTORY <name>/generated` and `TESTS`, set the warnings of `example_<name>_tests`, and
   add `add_standalone_build_test(<name>)`.
3. Build pds, and run `ctest`.

## Examples

| Example | Shows |
|---------|-------|
| [minimal](minimal/minimal.pds) | One entity, `Named`, with one `String` field |
