// Included within Slices. Sample four of the first 48 dumps, rotating by frame.
static constexpr unsigned stride = 12, probes = 4, queries = limits + 3 * probes;
struct Pair {
  unsigned ordinal, segment, format, x, y, copy_groups;
  bool complete;
} pairs[probes]{};
unsigned phase = 0, used = 0;
Pair* pending = nullptr;

void before(VkCommandBuffer cmd, unsigned tag, unsigned x, unsigned y, unsigned z) {
  unsigned kind = tag & 255;
  if (kind != 0) pending = nullptr;
  unsigned index = count.calls[3];
  if (kind == 3 && index % stride == phase && used < probes) {
    pending = &pairs[used++];
    *pending = {index, cuts + 1, tag >> 8, x, y, 0, false};
    stamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, pool, 2 + limits + 3 * (used - 1));
  } else if (pending && kind == 0) {
    pending->copy_groups = x * y * z;
  }
  dispatch(kind, x, y, z);
}
void after(VkCommandBuffer cmd, unsigned tag) {
  if (!pending) return;
  bool copy = (tag & 255) == 0;
  stamp(cmd, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, pool, 2 + limits + 3 * (used - 1) + 1 + copy);
  if (copy) {
    pending->complete = true;
    pending = nullptr;
  }
}
void report_pairs(uint64_t serial, uint64_t mask, double period,
                  PFN_vkGetQueryPoolResults read, VkDevice device) const {
  for (unsigned i = 0; i < used; ++i) {
    const auto& p = pairs[i];
    uint64_t t[3]{};
    if (!p.complete || read(device, pool, 2 + limits + 3 * i, 3, sizeof(t), t,
        sizeof(uint64_t), VK_QUERY_RESULT_64_BIT) != VK_SUCCESS) continue;
    __android_log_print(ANDROID_LOG_ERROR, "HarbourGPU",
        "resolve=%llu,%u,%u,%u,%u,%u,%u,%llu,%llu",
        (unsigned long long)serial, p.ordinal, p.segment, p.format, p.x, p.y, p.copy_groups,
        (unsigned long long)(((t[1] - t[0]) & mask) * period),
        (unsigned long long)(((t[2] - t[1]) & mask) * period));
  }
}
