"""Consumer for the aarch64 kestrel_core graph: Eigen and Catch2 only."""

from conan import ConanFile
from conan.tools.cmake import CMakeDeps, CMakeToolchain, cmake_layout


class KestrelCoreOnlyConan(ConanFile):
    name = "kestrel-core"
    version = "0.0.0"
    package_type = "application"
    settings = "os", "compiler", "build_type", "arch"

    def layout(self):
        # This recipe lives in conan/core-only/. Generators belong at the repo root
        # (build/aarch64-release/generators), next to the other profiles.
        self.folders.root = "../.."
        cmake_layout(self)

    def requirements(self):
        self.requires("eigen/3.4.0")
        self.requires("catch2/3.16.1")

    def generate(self):
        tc = CMakeToolchain(self)
        tc.generator = "Ninja"
        tc.cache_variables["KESTREL_CORE_ONLY"] = True
        tc.cache_variables["KESTREL_BUILD_TESTING"] = True
        tc.cache_variables["CMAKE_EXPORT_COMPILE_COMMANDS"] = True
        tc.cache_variables["CMAKE_CXX_SCAN_FOR_MODULES"] = False
        # ctest and catch_discover_tests (PRE_TEST) run the aarch64 binary
        # through qemu-user with the cross sysroot for the dynamic linker.
        tc.cache_variables["CMAKE_CROSSCOMPILING_EMULATOR"] = (
            "qemu-aarch64;-L;/usr/aarch64-linux-gnu"
        )
        tc.generate()
        CMakeDeps(self).generate()
