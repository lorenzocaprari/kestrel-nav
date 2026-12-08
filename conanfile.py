from conan import ConanFile
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout


class KestrelNavConan(ConanFile):
    name = "kestrel-nav"
    version = "0.0.0"
    package_type = "application"
    settings = "os", "compiler", "build_type", "arch"

    def layout(self):
        cmake_layout(self)

    def requirements(self):
        self.requires("eigen/3.4.0")
        self.requires("sophus/1.24.6")
        self.requires("ceres-solver/2.2.0")
        self.requires("gtsam/4.3.0")
        # OpenCV 4.14 satisfies "core must compile on 4.6+".
        self.requires("opencv/4.14.0")
        # ConanCenter ORT >= 1.23 pulls Eigen 5; stack forbids Eigen 5.
        # 1.18.1 is the newest Center package that still uses Eigen 3.4.
        # Source tarball comes via conan/global.conf → conan-sources when
        # github.com/microsoft/onnxruntime 404s.
        self.requires("onnxruntime/1.18.1")
        self.requires("behaviortree.cpp/4.9.0")
        self.requires("dbow3/0.0.1+1cc587b")
        self.requires("catch2/3.16.1")
        # Force shared transitive pins that Center packages disagree on.
        self.requires("boost/1.84.0", override=True)
        # ORT 1.18.1 ships ort.fbs.h asserting flatbuffers 23.5.26.
        self.requires("flatbuffers/23.5.26", override=True)

    def configure(self):
        # CPU-only laptop path. No CUDA. Avoid glog; keep METIS nested
        # dissection (not SuiteSparse/CHOLMOD GPL).
        self.options["onnxruntime"].with_cuda = False
        self.options["onnxruntime"].shared = False
        self.options["ceres-solver"].use_glog = False
        self.options["gtsam"].with_TBB = True
        self.options["gtsam"].build_unstable = False
        self.options["gtsam"].support_nested_dissection = True

        self.options["opencv"].shared = False
        self.options["opencv"].with_cuda = False
        self.options["opencv"].with_ffmpeg = False
        self.options["opencv"].with_gtk = False
        self.options["opencv"].with_qt = False
        self.options["opencv"].with_wayland = False
        self.options["opencv"].with_tesseract = False
        self.options["opencv"].with_quirc = False
        self.options["opencv"].with_protobuf = False
        self.options["opencv"].with_flatbuffers = False
        self.options["opencv"].with_openexr = False
        self.options["opencv"].with_webp = False
        self.options["opencv"].with_tiff = False
        self.options["opencv"].with_jpeg2000 = False
        self.options["opencv"].with_avif = False

    def generate(self):
        tc = CMakeToolchain(self)
        tc.generator = "Ninja"
        tc.cache_variables["KESTREL_BUILD_TESTING"] = True
        tc.cache_variables["CMAKE_EXPORT_COMPILE_COMMANDS"] = True
        # No C++ modules; GCC 14+ would inject -fmodules-ts otherwise.
        tc.cache_variables["CMAKE_CXX_SCAN_FOR_MODULES"] = False
        # Do NOT map imported configs (CMAKE_MAP_IMPORTED_CONFIG_*). Deps are
        # Release binaries, but CMakeDeps emits its files and IMPORTED_LOCATION_*
        # properties under the consumer's build_type suffix (e.g. _DEBUG), so a
        # Debug->Release map points CMake at an unset IMPORTED_LOCATION_RELEASE.
        # Profile consumer flags (user.kestrel:*) — not tools.build:*, so deps
        # keep stable package IDs and are not rebuilt with ASan/TSan.
        tc.extra_cxxflags = list(
            self.conf.get("user.kestrel:cxxflags", check_type=list, default=[])
        )
        tc.extra_cflags = list(
            self.conf.get("user.kestrel:cflags", check_type=list, default=[])
        )
        tc.extra_exelinkflags = list(
            self.conf.get("user.kestrel:exelinkflags", check_type=list, default=[])
        )
        tc.extra_sharedlinkflags = list(
            self.conf.get("user.kestrel:sharedlinkflags", check_type=list, default=[])
        )
        tc.generate()
        deps = CMakeDeps(self)
        deps.generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
