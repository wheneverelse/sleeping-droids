"""Use synthetic modules to test the private diagnostic generator."""
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from shader_trial import generate, stats, TARGETS, words


class ShaderTrial(unittest.TestCase):
    def test_stats(self):
        counts = stats(" %a = OpLoad %t %v\n%b = OpImageSampleExplicitLod %t %v\nOpReturn")
        self.assertEqual((counts["ops"], counts["loads"], counts["samples"]), (3,1,1))
        with self.assertRaises(ValueError):
            words(b"broken")

    @unittest.skipUnless(shutil.which("c++"), "needs a C++ compiler")
    def test_exact_input(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            (folder/"i023").mkdir()
            for key in TARGETS:
                (folder/"i023"/(key+"-0000000000000001.spv")).write_bytes(
                    struct.pack("<5I",0x07230203,0,0,0,0))
            def optimize(args, **kwargs):
                if args[0].name=="spirv-opt":
                    args[-1].write_bytes(struct.pack("<5I",0x07230203,0,0,0,1))
            with patch("shader_trial.subprocess.run",side_effect=optimize), \
                 patch("shader_trial.subprocess.check_output",return_value="OpReturn"), \
                 patch("builtins.print"):
                generate(folder,folder)
            code = """
#include <cstdint>
#include <cstring>
#include <cassert>
#define __android_log_print(...) ((void)0)
#include "optimized.h"
int main() {
  uint32_t src[5]={0x07230203,0,0,0,0};
  struct Input {const uint32_t* pCode; size_t codeSize;} info{src,sizeof(src)};
  uint64_t hash=0xe81e6c22e281a024ULL;
  harbour_shader::inspect(hash,2,info);
  assert(info.pCode==src);
  src[3]=3;
  harbour_shader::inspect(hash,1,info);
  assert(info.pCode==src);
  src[3]=0;
  harbour_shader::inspect(hash,1,info);
  assert(info.pCode!=src && info.pCode[4]==1);
}
"""
            subprocess.run(["c++","-std=c++17","-x","c++","-","-o","check"],
                           cwd=work,input=code,text=True,check=True)
            subprocess.run(["./check"],cwd=work,check=True)
