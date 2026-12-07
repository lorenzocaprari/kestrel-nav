from conan import ConanFile


class KestrelNavConan(ConanFile):
    name = "kestrel-nav"
    version = "0.0.0"
    package_type = "application"
    settings = "os", "compiler", "build_type", "arch"
    generators = "CMakeDeps", "CMakeToolchain"

    def requirements(self):
        self.requires("eigen/3.4.0")
        self.requires("sophus/1.24.6")
        self.requires("ceres-solver/2.2.0")
        self.requires("gtsam/4.3.0")
        # OpenCV 4.14 satisfies "core must compile on 4.6+".
        self.requires("opencv/4.14.0")
        # onnxruntime/1.18.1 is the stack pin (newer Center ORT pulls Eigen 5).
        # Deferred from this graph: github.com/microsoft/onnxruntime returns 404
        # from the current build host, so ConanCenter cannot fetch sources.
        # Re-add when the tarball is reachable; until then CMake finds it QUIET.
        self.requires("behaviortree.cpp/4.9.0")
        self.requires("dbow3/0.0.1+1cc587b")
        self.requires("catch2/3.16.1")
        # Force shared transitive pins that Center packages disagree on.
        self.requires("boost/1.84.0", override=True)

    def configure(self):
        # CPU-only laptop path. No CUDA. Avoid glog; keep METIS nested
        # dissection (not SuiteSparse/CHOLMOD GPL).
        self.options["onnxruntime"].with_cuda = False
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
