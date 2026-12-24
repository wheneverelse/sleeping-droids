from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

from gpu_packet import analyze, packets
from gpu_overlap import screens


class Packet(unittest.TestCase):
    def setUp(self):
        self.log = ('late=3 0,0,0,0,0,0,0,0,0,0 3,0,0,3,0,0,0,0,3,12288 '
                    '0,0,0,0,0,0,0,0,0,0 3,0,0,1,0,0,2,8192 0,0,0,0,0,0,0,0')
        self.packet = 'packet=3 1,0,0,0,0,0,0,0,1,dead,1 0,0,0,0,0,0,0,0,0,0,0'
        self.frames = [[dict(serial=i, uploads=4, frame=1) for i in (1, 2, 3)]]

    def test_accounting(self):
        def check(log):
            return list(analyze('test', self.frames, screens(self.log), packets(log)))
        self.assertIn('dead=1', '\n'.join(check(self.packet)))
        for text in ('', self.packet+'\n'+self.packet, self.packet.replace('dead,1', 'dead,2'),
                     self.packet.replace('1,dead', '2,dead'), self.packet.replace('dead','oops')):
            with self.assertRaises(ValueError):
                check(text)

    @unittest.skipUnless(shutil.which('c++'), 'requires a C++ compiler')
    def test_native_checker(self):
        root = Path(__file__).resolve().parents[1]
        sdk = Path(os.environ.get('ANDROID_HOME', Path.home()/'Library/Android/sdk'))
        headers = list((sdk/'ndk').glob('*/toolchains/llvm/prebuilt/*/sysroot/usr/include/vulkan/vulkan_core.h'))
        header = root/'.local/runtime/include/rex/graphics/vulkan/deferred_command_buffer.h'
        if not headers or not header.exists():
            self.skipTest('requires NDK and staged ReXGlue headers')
        # Reuse the actual deferred argument layout without linking Android.
        text = header.read_text()
        decl = text[text.index('  enum class Command {'):text.index('  void* WriteCommand(')]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'packet.cpp'
            src.write_text('''#include <vulkan/vulkan_core.h>
#include <cassert>
#include <algorithm>
#define HARBOUR_MERGE_STREAM 1
#include <cstring>
#include <vector>
namespace rex { size_t align(size_t n, size_t a){return (n+a-1)&~(a-1);} }
struct Probe {
''' + decl + '''
 std::vector<uintmax_t> command_stream_;
 #include "I-075-packet.h"
 public:
 void* add(Command c,size_t bytes=0) {
   size_t old=command_stream_.size();
   size_t count=rex::align(bytes,8)/8;
   command_stream_.resize(old+count+1);
   auto* p=command_stream_.data()+old;
   *reinterpret_cast<CommandHeader*>(p)={c,uint32_t(count)};
   if(c==Command::kVkBeginRendering){packet_previous_=packet_current_;packet_current_=old;}
   return p+1;
 }
 void begin(int view) {
   size_t off=rex::align(sizeof(ArgsVkBeginRendering),alignof(VkRenderingAttachmentInfo));
   auto* a=(ArgsVkBeginRendering*)add(Command::kVkBeginRendering,off+sizeof(VkRenderingAttachmentInfo));
   a->color_attachment_count=1;
   a->layer_count=1;
   auto* p=(VkRenderingAttachmentInfo*)((char*)a+off);
   p->imageView=(VkImageView)(uintptr_t)view;
   p->loadOp=VK_ATTACHMENT_LOAD_OP_LOAD;
   p->storeOp=VK_ATTACHMENT_STORE_OP_STORE;
 }
 void barrier(bool enter,bool extra=false) {
   size_t off=rex::align(sizeof(ArgsVkPipelineBarrier),alignof(VkBufferMemoryBarrier));
   auto* a=(ArgsVkPipelineBarrier*)add(Command::kVkPipelineBarrier,off+sizeof(VkBufferMemoryBarrier));
   a->buffer_memory_barrier_count=1;
   a->image_memory_barrier_count=extra;
   auto stages=VK_PIPELINE_STAGE_VERTEX_INPUT_BIT|VK_PIPELINE_STAGE_VERTEX_SHADER_BIT;
   a->src_stage_mask=enter ? stages : VK_PIPELINE_STAGE_TRANSFER_BIT;
   a->dst_stage_mask=enter ? VK_PIPELINE_STAGE_TRANSFER_BIT : stages;
   auto* p=(VkBufferMemoryBarrier*)((char*)a+off);
   p->buffer=(VkBuffer)1;
   p->srcQueueFamilyIndex=p->dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
   p->size=VK_WHOLE_SIZE;
   auto read=VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_INDEX_READ_BIT|VK_ACCESS_TRANSFER_READ_BIT;
   p->srcAccessMask=enter?read:VK_ACCESS_TRANSFER_WRITE_BIT;
   p->dstAccessMask=enter?VK_ACCESS_TRANSFER_WRITE_BIT:read;
 }
 unsigned pair(unsigned fault, bool attempt=false) {
   auto* draw=(ArgsVkDraw*)add(Command::kVkDraw,sizeof(ArgsVkDraw));
   draw->vertex_count=32;draw->instance_count=1;
   if(fault==9)draw->first_vertex=1;
   if(fault==3)add(Command::kVkDraw);
   add(Command::kVkEndRendering);
   if(fault==4)add(Command::kVkSetViewport);
   if(fault==7)add(Command::kVkDispatch);
   barrier(true,fault==5);
   size_t off=rex::align(sizeof(ArgsVkCopyBuffer),alignof(VkBufferCopy));
   auto* c=(ArgsVkCopyBuffer*)add(Command::kVkCopyBuffer,off+sizeof(VkBufferCopy));
   c->region_count=1;c->src_buffer=(VkBuffer)2;c->dst_buffer=(VkBuffer)1;
   ((VkBufferCopy*)((char*)c+off))->size=fault==6?8192:4096;
   barrier(false);
   begin(fault==2?2:1);
   auto original=command_stream_;
   bool merged=false;
   auto result=InspectVertexPacket((VkBuffer)1,4096,attempt?&merged:nullptr,fault==10?4096:0,32);
   if(attempt && !fault) {
     assert(merged);
     auto next=[&](size_t pos) {
       return pos+1+reinterpret_cast<CommandHeader*>(&original[pos])->arguments_size_elements;
     };
     auto end=next(next(0)), transfer=next(end);
     auto last=next(next(next(transfer)));
     std::vector<uintmax_t> expected(original.begin()+transfer,original.begin()+last);
     expected.insert(expected.end(),original.begin(),original.begin()+end);
     assert(command_stream_==expected);
   } else {
     assert(!merged);
     assert(command_stream_==original);
   }
   return result;
 }
};
int main(){
 for(unsigned fault=2;fault<=7;++fault){Probe p;p.begin(1);assert(p.pair(fault)==fault);}
 for(unsigned fault : {0u,2u,3u,4u,5u,6u,7u,9u,10u}){Probe trial;trial.begin(1);trial.pair(fault,true);}
 Probe p;p.begin(1);assert(p.pair(0)==0);assert(p.pair(0)==8);assert(p.pair(0)==0);
}
''')
            binary = Path(tmp)/'check'
            subprocess.run(['c++','-std=c++17','-I',root/'05-investigations',
                            '-idirafter',headers[0].parents[1],src,'-o',binary],check=True)
            subprocess.run([binary],check=True)
