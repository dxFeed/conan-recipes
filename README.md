# dxFeed Conan recipes

[Conan 2](https://conan.io) recipes for the packages of [dxFeed](https://dxfeed.com), such as the dxFeed Graal C/C++
API and its dependencies. The repository is a
[local recipes index](https://docs.conan.io/2/devops/devops_local_recipes_index.html): no Conan server is needed,
Conan reads the recipes from a clone and builds the packages on your machine.

## Recipes

| Recipe | What it is | CMake package and target | License |
|---|---|---|---|
| `dxfeed-graal-native-sdk` | [dxFeed Graal Native SDK](https://github.com/dxFeed/dxfeed-graal-native-sdk): the prebuilt native library (the dxFeed Java API compiled by GraalVM Native Image) and its C headers, downloaded from the SDK's GitHub releases and checked by SHA-256 | `dxfeed-graal-native-sdk`, `DxFeedGraalNativeSdk` | MPL-2.0 |
| `dxfeed-graal-cxx-api` | [dxFeed Graal C/C++ API](https://github.com/dxFeed/dxfeed-graal-cxx-api), built from source; the `with_c_api` option adds the C API | `dxFeedGraalCxxApi`; `dxfcxx::static` and, for the C API, `dxfcxx::dxfc_static` (`dxfcxx::dxfcxx` and `dxfcxx::dxfc` with `shared=True`) | MPL-2.0 |
| `ttldtor-config` | [ttldtor/config](https://github.com/ttldtor/config), a header-only C++20 library the C++ API uses | `config`, `config::config` | BSL-1.0 |
| `ttldtor-bits` | [ttldtor/bits](https://github.com/ttldtor/bits), a header-only C++20 library the C++ API uses | `bits`, `bits::bits` | BSL-1.0 |

Platforms: Windows x64, Linux x64 and arm64, macOS arm64; macOS x64 with the SDK 3.x only, since the SDK 4.0.0 has no
library for Intel Macs. Conan 2.2 or newer.

## Using the recipes

1. Clone this repository and add it as a remote:

   ```shell
   git clone https://github.com/dxFeed/conan-recipes.git
   conan remote add dxfeed ./conan-recipes --type=local-recipes-index
   ```

   Keep the `conancenter` remote: the C/C++ API takes its other dependencies (fmt and others) from Conan Center.

2. Require the API in `conanfile.txt` (or `conanfile.py`); it brings the SDK and the other packages. Both options are
   `False` by default:

   ```ini
   [requires]
   dxfeed-graal-cxx-api/[>=9.2 <10]

   [options]
   dxfeed-graal-cxx-api/*:shared=False
   dxfeed-graal-cxx-api/*:with_c_api=True

   [generators]
   CMakeDeps
   CMakeToolchain
   ```

3. Install, building what is missing from the recipes. The C++ libraries need C++20: set `compiler.cppstd=20` in
   the profile or on the command line. If you have no Conan profile yet, run `conan profile detect` first.

   ```shell
   conan install . --output-folder=build --build=missing -s compiler.cppstd=20
   ```

4. Use the package in CMake (configure with `"-DCMAKE_TOOLCHAIN_FILE=build/conan_toolchain.cmake"`):

   ```cmake
   find_package(dxFeedGraalCxxApi CONFIG REQUIRED)
   target_link_libraries(app PRIVATE dxfcxx::static)  # dxfcxx::dxfcxx with shared=True
   ```

5. The SDK is a shared library, and the program finds it at run time: run the program in the environment of
   `conanrun.sh` (`conanrun.bat` on Windows) that `conan install` writes next to the toolchain, or copy the library
   next to the program: repeat the `conan install` command with
   `--deployer=runtime_deploy --deployer-folder=<folder of the program>` (Conan 2.5 or newer; Conan marks this deployer
   as experimental).

On Windows, `compiler.runtime=static` in the profile takes the SDK build with the static C runtime.

The SDK library is large (55-96 MB, by platform and version), so it comes as a separate recipe with its own version, as
in the other dxFeed Graal APIs. The recipe downloads it; nothing is rebuilt.

## Updating

`git pull` in the clone brings new versions; Conan sees them at the next `conan install`.

Maintainers add an upstream version with `python3 scripts/update-recipe.py <recipe> <version>` (it needs PyYAML,
which Conan installs) or with the "Update a recipe" workflow, which opens a pull request. The workflow also runs
every day and opens pull requests for the latest upstream releases the recipes do not have yet. A version of the C/C++
API takes the version of the SDK it was released with (`graal-native-sdk` in its `conandata.yml`), so the recipe of that
SDK goes first. GitHub does not list the checks of CI in a pull request of the workflow: merge it after the comment
"CI passed".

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
