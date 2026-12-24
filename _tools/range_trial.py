"""Generate an isolated Android CPU trial from the local ReXGlue RequestRanges body."""
import argparse
from pathlib import Path
import textwrap


def trial(source):
    start = source.index('bool SharedMemory::RequestRanges(')
    end = source.index('bool SharedMemory::RequestRange(', start)
    body = source[start:end].strip()
    first = body.index('  std::vector<std::pair<uint32_t, uint32_t>> merged_ranges;')
    last = body.index('  for (const std::pair<uint32_t, uint32_t>& range : merged_ranges)')
    prefix = body[first:last]
    if prefix.count('merged_ranges.resize(merged_write + 1);') != 1:
        raise ValueError('unexpected merge path')
    multi = prefix.split('\n', 1)[1].replace('merged_ranges', 'storage')
    optimized = body[:first] + """  using Range = std::pair<uint32_t, uint32_t>;
  std::span<const Range> merged_ranges;
  std::vector<Range> storage;
  if (count == 1) {
    const auto [start, length] = ranges[0];
    if (!length) return true;
    if (start > kBufferSize || length > kBufferSize - start) return false;
    merged_ranges = {ranges, 1};
  } else {
""" + textwrap.indent(multi, '  ') + """    merged_ranges = storage;
  }

""" + body[last:]
    return (body.replace('SharedMemory::RequestRanges', 'baseline') + '\n' +
            optimized.replace('SharedMemory::RequestRanges', 'candidate'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.write_text(trial(args.source.read_text()))
