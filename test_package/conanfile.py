from conan import ConanFile
from conan.tools.env import VirtualRunEnv


class MagnumBindingsTestConan(ConanFile):
    settings = "os", "arch", "compiler", "build_type"
    test_type = "explicit"

    def requirements(self):
        self.requires(self.tested_reference_str)

    def generate(self):
        VirtualRunEnv(self).generate()

    def test(self):
        python = self.dependencies["cpython"].conf_info.get("user.cpython:python")
        self.run(
            f'"{python}" -c "from magnum import Vector2; print(Vector2(1.0, 2.0))"',
            env="conanrun",
        )
