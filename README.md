# dxFeed Conan recipes

[Conan 2](https://conan.io) recipes for the packages of [dxFeed](https://dxfeed.com), such as the dxFeed Graal C/C++
API and its dependencies. The repository is a
[local recipes index](https://docs.conan.io/2/devops/devops_local_recipes_index.html): no Conan server is needed,
Conan reads the recipes from a clone and builds the packages on your machine.

> [!NOTE]
> The recipe of the C/C++ API itself, `dxfeed-graal-cxx-api`, gets its first version with the next release of the
> C/C++ API. Until then, use the [releases of the C/C++ API](https://github.com/dxFeed/dxfeed-graal-cxx-api/releases)
> or build it from source.

## Recipes

| Recipe | What it is | CMake package and target | License |
|---|---|---|---|
| `dxfeed-graal-native-sdk` | [dxFeed Graal Native SDK](https://github.com/dxFeed/dxfeed-graal-native-sdk): the prebuilt native library (the dxFeed Java API compiled by GraalVM Native Image) and its C headers, downloaded from the SDK's GitHub releases and checked by SHA-256 | `dxfeed-graal-native-sdk`, `DxFeedGraalNativeSdk` | MPL-2.0 |
| `dxfeed-graal-cxx-api` (coming) | [dxFeed Graal C/C++ API](https://github.com/dxFeed/dxfeed-graal-cxx-api), built from source; the `with_c_api` option adds the C API | `dxFeedGraalCxxApi`; `dxfcxx::static` (`dxfcxx::dxfcxx` with `shared=True`) | MPL-2.0 |
| `ttldtor-config` | [ttldtor/config](https://github.com/ttldtor/config), a header-only C++20 library the C++ API uses | `config`, `config::config` | BSL-1.0 |
| `ttldtor-bits` | [ttldtor/bits](https://github.com/ttldtor/bits), a header-only C++20 library the C++ API uses | `bits`, `bits::bits` | BSL-1.0 |

Platforms: Windows x64, Linux x64 and arm64, macOS x64 and arm64. Conan 2.2 or newer.

## Using the recipes

1. Clone this repository and add it as a remote:

   ```shell
   git clone https://github.com/dxFeed/conan-recipes.git
   conan remote add dxfeed ./conan-recipes --type=local-recipes-index
   ```

   Keep the `conancenter` remote: the C/C++ API takes its other dependencies (fmt and others) from Conan Center.

2. Require the packages in `conanfile.txt` (or `conanfile.py`):

   ```ini
   [requires]
   dxfeed-graal-native-sdk/3.20.0
   ttldtor-config/1.0.3
   ttldtor-bits/1.0.0

   [generators]
   CMakeDeps
   CMakeToolchain
   ```

3. Install, building what is missing from the recipes. The C++ libraries need C++20: set `compiler.cppstd=20` in
   the profile or on the command line.

   ```shell
   conan install . --build=missing -s compiler.cppstd=20
   ```

4. Use the packages in CMake:

   ```cmake
   find_package(dxfeed-graal-native-sdk CONFIG REQUIRED)
   find_package(config CONFIG REQUIRED)
   find_package(bits CONFIG REQUIRED)
   target_link_libraries(app PRIVATE DxFeedGraalNativeSdk config::config bits::bits)
   ```

5. The SDK is a shared library, and the program finds it at run time: run the program in the environment of
   `conanrun.sh` (`conanrun.bat` on Windows) that `conan install` writes next to the toolchain, or copy the library
   next to the program with `conan install . --deployer=runtime_deploy --deployer-folder=<folder of the program>`
   (Conan 2.5 or newer; Conan marks this deployer as experimental).

On Windows, `compiler.runtime=static` in the profile takes the SDK build with the static C runtime.

The SDK library is large (55-70 MB per platform), so it comes as a separate recipe with its own version, as in the
other dxFeed Graal APIs. The recipe downloads it; nothing is rebuilt.

## Updating

`git pull` in the clone brings new versions; Conan sees them at the next `conan install`.

Maintainers add an upstream version with `python3 scripts/update-recipe.py <recipe> <version>` (it needs PyYAML,
which Conan installs) or with the "Update a recipe" workflow, which opens a pull request. The workflow also runs
every day and opens pull requests for the latest upstream releases the recipes do not have yet.

## Layout

The layout of Conan Center Index: `recipes/<name>/config.yml` lists the versions, `recipes/<name>/all/` holds
`conanfile.py`, `conandata.yml` (sources and hashes) and `test_package/`. A version with sources in `conandata.yml` but
not in `config.yml` is not published yet: the remote does not offer it, CI builds it.

## Contributing

Issues and pull requests are welcome. Check a recipe with
`conan create recipes/<name>/all --version <version> --build=missing -s compiler.cppstd=20`.

## License

The files of this repository are under the [Mozilla Public License 2.0](LICENSE). The packaged libraries keep their own
licenses, listed above.
