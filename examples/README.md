# Examples

Example `.pds` schemas, and what the generator `pdsc` writes for them. Each new feature of `pdsc`
gets an example here, or extends one, so the examples show every feature and its output.

## Layout

Each example is a folder with its schema, a test, and a `generated` folder: the self-contained
library that `pdsc` writes, with one folder per output language:

```
examples/
├── CMakeLists.txt
└── minimal/
    ├── minimal.pds
    ├── minimal_test.cpp  GoogleTest tests that use the generated library
    └── generated/
        ├── fbs/          the FlatBuffers schemas, for flatc and other FlatBuffers tools
        └── cpp/          a CMake library: the pds classes, the FlatBuffers code and the runtime
```

- **`fbs/`:** `<schema>.fbs`, and `pds/header.fbs`, the header of every entity file.
- **`cpp/`:**
  - `CMakeLists.txt`: the library, and the pds runtime library
  - `pds/`: the pds runtime library, with `header_generated.h`
  - `<schema>_generated.h`, written by `flatc` from the `.fbs` file
  - `<namespace>/<schema>_pds.h` and `.cpp`: the classes `X`, `XEdit` and `XView` of each entity
  - `<namespace>/<schema>_packing.h` and `.cpp`: the `Pack()` function of each entity
- **Other languages**, such as Python, C# and Rust, get their own folder next to `cpp/` when
  `pdsc` supports them.

The generated files are written by the build, and ignored by git. Do not edit them by hand.

## Building

Configuring pds runs `pdsc` on every example, with `pds_add_library()` in
`examples/CMakeLists.txt`, and writes its `generated` folder. The build then builds the `cpp/`
library of each example, and checks the warnings of the runtime with the first one. `ctest` runs
the tests of the examples, and a pytest test of `pdsc` checks that every example schema can be
generated.

## Adding an example

1. Create `examples/<name>/<name>.pds`.
2. Add `pds_add_library(example_<name> ...)` to `examples/CMakeLists.txt`, with
   `OUTPUT_DIRECTORY <name>/generated`, and add `<name>/<name>_test.cpp` to `examples_test`.
3. Build pds, and run `ctest`.

## Examples

| Example | Shows |
|---------|-------|
| [minimal](minimal/minimal.pds) | One entity, `Named`, with one `String` field |
