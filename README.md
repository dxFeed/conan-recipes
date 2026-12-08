# dxFeed Conan recipes

[Conan 2](https://conan.io) recipes for the packages of [dxFeed](https://dxfeed.com), such as the dxFeed Graal C/C++
API and its dependencies. The repository is a
[local recipes index](https://docs.conan.io/2/devops/devops_local_recipes_index.html): no Conan server is needed,
Conan reads the recipes from a clone and builds the packages on your machine.

> [!NOTE]
> The repository is being set up: the recipes below are added as they become ready. Until then, use the
> [releases of the C/C++ API](https://github.com/dxFeed/dxfeed-graal-cxx-api/releases) or build it from source.

## Recipes

| Recipe | What it is | License |
|---|---|---|
| `dxfeed-graal-native-sdk` | [dxFeed Graal Native SDK](https://github.com/dxFeed/dxfeed-graal-native-sdk): the prebuilt native library (the dxFeed Java API compiled by GraalVM Native Image) and its C headers, downloaded from the SDK's GitHub releases and checked by SHA-256 | MPL-2.0 |
| `dxfeed-graal-cxx-api` | [dxFeed Graal C/C++ API](https://github.com/dxFeed/dxfeed-graal-cxx-api), built from source; the `with_c_api` option adds the C API | MPL-2.0 |
| `config`, `bits` | header-only libraries the C++ API uses: [ttldtor/config](https://github.com/ttldtor/config), [ttldtor/bits](https://github.com/ttldtor/bits) | BSL-1.0 |

Platforms: Windows x64, Linux x64 and arm64, macOS x64 and arm64. Conan 2.2 or newer.

## Using the recipes

1. Clone this repository and add it as a remote:

   ```shell
   git clone https://github.com/dxFeed/conan-recipes.git
   conan remote add dxfeed ./conan-recipes --type=local-recipes-index
   ```

2. Require the package in `conanfile.txt` (or `conanfile.py`):

   ```ini
   [requires]
   dxfeed-graal-cxx-api/<version>

   [generators]
   CMakeDeps
   CMakeToolchain
   ```

   For the C API as well: `[options]` with `dxfeed-graal-cxx-api/*:with_c_api=True`.

3. Install, building what is missing from the recipes:

   ```shell
   conan install . --build=missing
   ```

4. Use the package in CMake:

   ```cmake
   find_package(dxFeedGraalCxxApi CONFIG REQUIRED)
   target_link_libraries(app PRIVATE dxfcxx::dxfcxx)
   ```

`shared=True` gives the shared library; `compiler.runtime=static` in the profile gives the static MSVC runtime.

The SDK library is large (55-70 MB per platform), so it comes as a separate recipe with its own version, as in the
other dxFeed Graal APIs. The recipe downloads it; nothing is rebuilt.

## Updating

`git pull` in the clone brings new versions; Conan sees them at the next `conan install`.

## Layout

The layout of Conan Center Index: `recipes/<name>/config.yml` lists the versions, `recipes/<name>/all/` holds
`conanfile.py`, `conandata.yml` (sources and hashes) and `test_package/`.

## Contributing

Issues and pull requests are welcome. Check a recipe with `conan create recipes/<name>/all --version <version>`.

## License

The files of this repository are under the [Mozilla Public License 2.0](LICENSE). The packaged libraries keep their own
licenses, listed above.
