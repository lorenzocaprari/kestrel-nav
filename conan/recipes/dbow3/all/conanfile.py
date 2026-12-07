from conan import ConanFile
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.files import copy, get, replace_in_file, rmdir
import os

required_conan_version = ">=2"


class Dbow3Conan(ConanFile):
    name = "dbow3"
    description = "DBoW3 bag-of-words place recognition (pinned commit; no upstream release)."
    license = "BSD-3-Clause"
    url = "https://github.com/lorenzocaprari/kestrel-nav"
    homepage = "https://github.com/rmsalinas/DBow3"
    topics = ("slam", "place-recognition", "bow", "computer-vision")
    package_type = "library"
    settings = "os", "arch", "compiler", "build_type"
    options = {
        "shared": [True, False],
        "fPIC": [True, False],
    }
    default_options = {
        "shared": False,
        "fPIC": True,
    }

    def config_options(self):
        if self.settings.os == "Windows":
            del self.options.fPIC

    def configure(self):
        if self.options.shared:
            self.options.rm_safe("fPIC")

    def layout(self):
        cmake_layout(self, src_folder="src")

    def requirements(self):
        self.requires("opencv/[>=4.6 <5]", transitive_headers=True, transitive_libs=True)

    def source(self):
        get(self, **self.conan_data["sources"][self.version], strip_root=True)

    def generate(self):
        tc = CMakeToolchain(self)
        tc.variables["BUILD_UTILS"] = False
        tc.variables["BUILD_TESTS"] = False
        tc.variables["BUILD_SHARED_LIBS"] = self.options.shared
        tc.variables["USE_CONTRIB"] = False
        tc.variables["INSTALL_DOC"] = False
        tc.generate()
        deps = CMakeDeps(self)
        deps.generate()

    def _patch_sources(self):
        replace_in_file(
            self,
            os.path.join(self.source_folder, "CMakeLists.txt"),
            "CMAKE_MINIMUM_REQUIRED(VERSION 2.8)",
            "cmake_minimum_required(VERSION 3.15)",
        )
        # Utils/tests pull extras we do not need for the library package.
        replace_in_file(
            self,
            os.path.join(self.source_folder, "CMakeLists.txt"),
            "OPTION(BUILD_UTILS\t\"Set to OFF to not build utils\" ON)",
            "OPTION(BUILD_UTILS \"Set to OFF to not build utils\" OFF)",
        )

    def build(self):
        self._patch_sources()
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        copy(self, "LICENSE.txt", src=self.source_folder, dst=os.path.join(self.package_folder, "licenses"))
        cmake = CMake(self)
        cmake.install()
        rmdir(self, os.path.join(self.package_folder, "lib", "cmake"))

    def package_info(self):
        self.cpp_info.set_property("cmake_file_name", "dbow3")
        self.cpp_info.set_property("cmake_target_name", "dbow3::dbow3")
        self.cpp_info.libs = ["DBoW3"]
        self.cpp_info.requires = ["opencv::opencv"]
