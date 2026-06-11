from conan import ConanFile
from conan.errors import ConanException, ConanInvalidConfiguration
from conan.tools.build import check_min_cppstd
from conan.tools.cmake import CMake, CMakeDeps, CMakeToolchain, cmake_layout
from conan.tools.env import VirtualRunEnv
from conan.tools.files import copy, rmdir, unzip, update_conandata
from conan.tools.microsoft import check_min_vs, is_msvc
from conan.tools.scm import Git

import glob
import os


required_conan_version = ">=2.28"


class MagnumBindingsConan(ConanFile):
    name = "magnum-bindings"
    version = "2026.dev"
    description = "Python bindings and C++ binding helpers for the Magnum graphics middleware"
    topics = ("conan", "corrade", "magnum", "graphics", "rendering", "python", "pybind11")
    url = "https://github.com/TUM-CONAN/conan-magnum-bindings"
    homepage = "https://magnum.graphics"
    license = "MIT"
    package_type = "library"

    settings = "os", "arch", "compiler", "build_type"
    options = {
        "shared": [True, False],
        "fPIC": [True, False],
        "with_python": [True, False],
        "build_tests": [True, False],
        "build_python_bindings_rtld_global": [True, False],
        "python_bindings_static_plugins": [None, "ANY"],
        "python_bindings_dll_path": [None, "ANY"],
    }
    default_options = {
        "shared": False,
        "fPIC": True,
        "with_python": True,
        "build_tests": False,
        "build_python_bindings_rtld_global": True,
        "python_bindings_static_plugins": None,
        "python_bindings_dll_path": None,
        "corrade/*:build_deprecated": True,
        "corrade/*:with_pluginmanager": True,
        "corrade/*:with_utility": True,
        "corrade/*:with_rc": True,
        "magnum/*:build_deprecated": False,
        "magnum/*:build_plugins_static": False,
        "magnum/*:with_gl": True,
        "magnum/*:with_glfwapplication": True,
        "magnum/*:with_materialtools": True,
        "magnum/*:with_meshtools": True,
        "magnum/*:with_primitives": True,
        "magnum/*:with_scenegraph": True,
        "magnum/*:with_scenetools": True,
        "magnum/*:with_shaders": True,
        "magnum/*:with_shadertools": True,
        "magnum/*:with_text": True,
        "magnum/*:with_texturetools": True,
        "magnum/*:with_trade": True,
        "cpython/*:env_vars": True,
    }

    _source_commit = "cc0b028e4ad45fc55ce6a882b44d07336ac4cf72"

    def export(self):
        update_conandata(self, {"sources": {
            "commit": self._source_commit,
            "url": "https://github.com/mosra/magnum-bindings.git",
        }})

    def config_options(self):
        if self.settings.os == "Windows":
            del self.options.fPIC

    def configure(self):
        if self.options.shared:
            self.options.rm_safe("fPIC")
            self.options["corrade"].shared = True
            self.options["magnum"].shared = True

        if self.options.with_python:
            self.options["magnum"].with_glfwapplication = True
            self.options["magnum"].with_sdl2application = True
            if self.settings.os == "Macos":
                self.options["magnum"].with_windowlesscglapplication = True
            elif self.settings.os == "Windows":
                self.options["magnum"].with_windowlesswglapplication = True
            elif self.settings.os == "Linux":
                self.options["magnum"].target_egl = True
                self.options["magnum"].with_windowlesseglapplication = True
                self.options["magnum"].with_windowlessglxapplication = True

    def requirements(self):
        self.requires("magnum/2026.dev@camposs/stable")
        self.requires("corrade/2026.dev@camposs/stable", transitive_headers=True, transitive_libs=True)

        if self.options.with_python:
            self.requires("cpython/3.10.14@camposs/stable")
            self.requires("glfw/3.4", transitive_headers=True, transitive_libs=True)
            self.requires("sdl/2.32.10", transitive_headers=True, transitive_libs=True)
            self.requires("pybind11/3.0.1")

    def validate(self):
        if self.settings.compiler.get_safe("cppstd"):
            check_min_cppstd(self, "11")
        if is_msvc(self):
            check_min_vs(self, 191)
        if not self.options.with_python:
            if self.options.python_bindings_static_plugins:
                raise ConanInvalidConfiguration("python_bindings_static_plugins requires with_python=True")
            if self.options.python_bindings_dll_path:
                raise ConanInvalidConfiguration("python_bindings_dll_path requires with_python=True")
        if self.options.python_bindings_dll_path and self.settings.os != "Windows":
            raise ConanInvalidConfiguration("python_bindings_dll_path is only used on Windows")

    def source(self):
        sources = self.conan_data["sources"]
        git = Git(self)
        git.clone(url=sources["url"], target=".")
        git.checkout(commit=sources["commit"])

    def layout(self):
        cmake_layout(self, src_folder="source")

    def generate(self):
        runenv = VirtualRunEnv(self)
        runenv.generate()

        tc = CMakeToolchain(self)
        tc.variables["LIB_SUFFIX"] = ""
        tc.variables["MAGNUM_BUILD_STATIC"] = not self.options.shared
        tc.variables["MAGNUM_BUILD_STATIC_PIC"] = not self.options.shared and self.options.get_safe("fPIC", False)
        tc.variables["MAGNUM_WITH_PYTHON"] = self.options.with_python
        tc.variables["MAGNUM_BUILD_TESTS"] = self.options.build_tests
        if self.options.with_python and not self.options.shared and self.settings.os != "Windows":
            tc.variables["MAGNUM_BUILD_PYTHON_BINDINGS_RTLD_GLOBAL"] = self.options.build_python_bindings_rtld_global
        if self.options.with_python:
            python = self.dependencies["cpython"].conf_info.get("user.cpython:python")
            python_root = self.dependencies["cpython"].package_folder.replace("\\", "/")
            tc.variables["PYBIND11_FINDPYTHON"] = True
            tc.variables["Python_EXECUTABLE"] = python.replace("\\", "/")
            tc.variables["Python_ROOT_DIR"] = python_root
            tc.variables["Python3_EXECUTABLE"] = python.replace("\\", "/")
            tc.variables["Python3_ROOT_DIR"] = python_root
        if self.options.python_bindings_static_plugins:
            tc.variables["MAGNUM_PYTHON_BINDINGS_STATIC_PLUGINS"] = str(self.options.python_bindings_static_plugins)
        if self.options.python_bindings_dll_path:
            tc.variables["MAGNUM_PYTHON_BINDINGS_DLL_PATH"] = str(self.options.python_bindings_dll_path)

        tc.variables["Corrade_ROOT"] = self.dependencies["corrade"].package_folder.replace("\\", "/")
        tc.variables["Magnum_ROOT"] = self.dependencies["magnum"].package_folder.replace("\\", "/")
        tc.generate()

        deps = CMakeDeps(self)
        deps.set_property("corrade", "cmake_find_mode", "none")
        deps.set_property("magnum", "cmake_find_mode", "none")
        deps.generate()

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()

    def package(self):
        copy(self, "LICENSE", src=self.source_folder, dst=os.path.join(self.package_folder, "licenses"))
        cmake = CMake(self)
        cmake.install()
        rmdir(self, os.path.join(self.package_folder, "lib", "cmake"))

        if self.options.with_python:
            python = self.dependencies["cpython"].conf_info.get("user.cpython:python")
            setup_glob = os.path.join(self.build_folder, str(self.settings.build_type), "src", "python", "setup.py")
            setup_files = glob.glob(setup_glob)
            if not setup_files:
                setup_files = glob.glob(os.path.join(self.build_folder, "src", "python", "setup.py"))
            if not setup_files:
                raise ConanException("Magnum Bindings did not generate src/python/setup.py")
            self.run(
                f'"{python}" "{setup_files[0]}" install --prefix="{self.package_folder}"',
                env="conanrun",
            )
            for egg in glob.glob(os.path.join(self.package_folder, "lib", "python*", "site-packages", "*.egg")):
                unzip(self, egg, destination=os.path.dirname(egg))
                os.unlink(egg)

    def package_info(self):
        self.cpp_info.set_property("cmake_find_mode", "none")
        self.cpp_info.builddirs = [
            os.path.join("share", "cmake", "MagnumBindings"),
            os.path.join("share", "cmake", "MagnumBindings", "modules"),
        ]
        self.cpp_info.includedirs = ["include"]
        self.cpp_info.libdirs = []
        self.cpp_info.bindirs = []

        if self.options.with_python:
            python_paths = glob.glob(os.path.join(self.package_folder, "lib", "python*", "site-packages"))
            if python_paths:
                self.runenv_info.prepend_path("PYTHONPATH", python_paths[0])
                self.buildenv_info.prepend_path("PYTHONPATH", python_paths[0])
