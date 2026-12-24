# code-foundry

One small, real program every day, picking up at Day 14.
Author: Mashhood Ali

Days 1-13 live in two sister repos: the odd days (1, 3, 5, 7, 9,
11, 13) in cpp-foundry and the even days (2, 4, 6, 8, 10, 12) in
py-foundry. This repo continues the streak from Day 14 to Day 46:
33 programs, alternating Python command-line tools and C++
data structures and systems pieces. Every program does one job,
runs from the terminal, and prints its result in plain text.
Nothing here is a web app, a GUI, or a service. The Python tools
use only the standard library. The C++ programs are single
header-plus-demo pairs with no outside libraries.

## Screenshots

All six screenshots below are real terminal output, captured
11 Dec 2026 by running the programs on this Linux VM. None is
a mockup.

![File organizer dry run](screenshots/organizer-dry-run.png)
The Day 14 file organizer previewing moves with `--dry-run`
over a 7-file demo folder. Nothing was moved.

![Disk usage report](screenshots/diskusage.png)
The Day 18 disk usage report with its bar chart, run inside
the same 7-file demo folder (14.2 KB total).

![Access log summary](screenshots/logalyzer.png)
The Day 24 access log summary. The repo ships no sample log,
so this run used a combined-format log written for the run
(8 requests plus 1 bad line, same requests as the py-foundry
sample log with referer and user-agent fields added). The
common-format sample log does not work here: logalyzer needs
combined format, and on that file it reports 0 requests and
10 malformed lines skipped.

![LRU cache demo](screenshots/lru-demo.png)
The Day 15 LRU cache self-check passing.

![Huffman coding demo](screenshots/huffman-demo.png)
The Day 27 Huffman code table and compression result: 408
bits down to 200 bits, 51% saved.

![Segment tree demo](screenshots/segment-tree-demo.png)
The Day 35 segment tree checks passing, including the
100,000-operation randomized check against a naive array
(33,334 range adds and 66,666 range sums).

## What is real, and what is not

Real: every program listed below is in the repo, with the file
paths shown. The Python tools are real command-line tools: they
read real folders, logs, CSV files and URLs, and they write real
output files (reports, manifests, undo logs). The C++ programs are
real implementations, not sketches: the LRU cache, rate limiter,
thread pool, memory pool, blocking queue, trie, Huffman codec,
disjoint set, Bloom filter, consistent hash ring, segment tree,
Dijkstra router, Aho-Corasick matcher, Fenwick tree, timer wheel and
skip list
each have a demo in `main.cpp` that checks its behaviour with
assertions and prints which checks passed. The complexity claims
(O(1) cache lookups, O(log n) range updates, O(m) trie lookup for
a word of length m) describe the algorithms as written, and the
code is short enough to check by reading it.

Not real: there is no benchmark suite and no measured timing
numbers anywhere in this README, because none were measured. Do
not read "fast" in a program description as a measured speed: it
means the algorithm avoids wasted work (grouping files by size
before hashing them, hashing only files whose size or time changed).
The demo programs print "All ... checks passed" when their own
assertions hold; that is a self-check of the code in the repo, not
an outside test suite and not a guarantee for every input. The
example outputs in this README were re-run for this draft
on 11 Dec 2026 and match what the programs printed: the
Huffman demo printed 408 bits down to 200 bits (51% saved)
and the segment tree demo printed its 100,000-operation
randomized check passing. The secret scanner finds patterns that look like secrets;
it cannot tell a real leaked key from a fake example, so every
finding still needs a human to look at it.

## Programs

### Python tools

| Day | Program | What it does | Run it |
|---|---|---|---|
| 14 | File organizer | Sorts loose files into Images, Documents, Audio, Video, Archives, Code and Other by extension; never overwrites, records every move in a JSON undo log | `python3 organizer.py ~/Downloads --dry-run` |
| 16 | Duplicate finder | Groups files by size, then SHA-256 hashes only same-size files; `--delete` moves duplicates to trash, `--restore` puts them back | `python3 dupfind.py ~/Downloads --dry-run` |
| 18 | Disk usage analyzer | One walk totals every directory and lists the largest files and folders with a bar chart | `python3 diskusage.py ~/Downloads --top 10` |
| 20 | Incremental backup | Copies only new or changed files (size and time first, SHA-256 only when those moved); JSON manifest, `--verify`, `--delete` | `python3 backup.py ~/Projects ~/Backups/projects --dry-run` |
| 22 | Secret scanner | Scans a tree for AWS keys, GitHub and Slack tokens, Stripe keys, Google API keys, JWTs, private key headers and high-entropy secret-like values; findings mask the secret itself | `python3 secretscan.py ~/Projects/my-app` |
| 24 | Access log analyzer | Reads Apache/Nginx combined-format logs: totals, status codes by class, busiest hour, top IPs and endpoints, 404s, bot traffic | `python3 logalyzer.py access.log --top 5` |
| 26 | Link checker | Checks URLs concurrently, HEAD first with GET fallback, follows redirects hop by hop, retries transient failures; exit code 1 when any URL is broken | `python3 linkcheck.py https://example.com` |
| 28 | .env linter | Lints `.env` files: duplicate keys, bad key names, bare lines, unclosed quotes, empty values, placeholders, unresolved `${VAR}` references, drift from `.env.example` | `python3 envlint.py .env --example .env.example` |
| 30 | Checksum manifest | Creates a SHA-256 manifest of a directory tree in plain `sha256sum` format, then verifies it later (OK / FAILED / MISSING / NEW) | `python3 checksum.py create ~/project -o checksums.sha256` |
| 32 | File watcher | Runs a command whenever watched files change; size plus SHA-256 detection, so a bare `touch` never triggers a run; bursts collapse into one run after the debounce window | `python3 watchrun.py src -- python -m pytest -q` |
| 34 | CSV profiler | Profiles a CSV/TSV before you trust it: row and column counts, ragged and duplicate rows, per-column type, nulls, distinct values, most common values, numeric stats | `python3 csvprofile.py data.csv` |
| 36 | JSON diff | Structural diff of two JSON files by value, not text: added/removed/changed with `$.a.b[0]` paths, `--ignore` for volatile keys, `--tolerance` for float wobble, `--unordered` compares arrays as multisets, duplicate keys warned about; exit 1 when they differ | `python3 jsondiff.py old.json new.json` |
| 38 | Cron next-run calculator | Parses a 5-field cron expression (lists, ranges, steps, JAN/MON names, Sunday as 0 or 7, @daily-style aliases), explains each field, and lists the next run times; day-of-month/day-of-week OR rule handled the way real cron does it; impossible dates like 31 February error out instead of looping | `python3 cronnext.py "*/15 9-17 * * MON-FRI" --count 3` |
| 40 | Archive inspector | Reads a zip or tar (.tar/.tar.gz/.tar.bz2/.tar.xz, detected from content, not extension) directory without extracting anything: entry counts, uncompressed size, expansion ratio, largest files, and a SAFE/UNSAFE verdict flagging `..` traversal and absolute or drive-letter paths, symlink/hardlink targets that escape the archive root, duplicate entries that would overwrite on extract, encrypted zip entries, and zip-bomb expansion over 100x on entries above 10 MB; `--json` for scripts; exit 1 when unsafe | `python3 archivecheck.py release.zip` |
| 42 | Batch renamer | Regex batch rename with backreferences, a `{n:03d}` counter and `{stem}`/`{ext}`/`{name}` placeholders; dry run by default, `--apply` to rename; the whole batch is planned and refused on duplicate targets, targets that already exist, or names that escape the folder; renames run in two phases through temporary names so swaps and chains cannot clobber files; `--undo` reverses the last batch from its JSON log; `--ext`, `--recursive`, `--json`, `--self-test` | `python3 renamer.py ~/Photos --find 'IMG_(\d+)' --replace 'trip-{n:03d}{ext}'` |
| 44 | Markdown link checker | Checks local links, images and `#anchors` in Markdown files, fully offline: target files must exist and anchors must match a heading under GitHub's slug rules (repeated headings get `-1`, `-2` suffixes); inline and reference-style links understood, links in fenced code and inline code ignored, external URLs skipped on purpose so it is deterministic in CI; `--json`, `--self-test`; exit 1 when any link is broken | `python3 mdlinks.py docs/` |
| 46 | Dependency auditor | Parses every `.py` file with `ast` and compares third-party imports against `requirements.txt`: imported-but-undeclared and declared-but-unused, with file:line locations; standard-library and local imports separated out, import-to-distribution aliases mapped (`yaml` is PyYAML, `PIL` is Pillow, `cv2` is opencv-python) under PEP 503 name normalisation, `try/except ImportError` imports reported as optional, literal dynamic imports counted, nested `-r` includes followed; `--strict`, `--json`, `--self-test`; exit 1 when anything is missing | `python3 depcheck.py ~/Projects/my-app` |

### C++ data structures and systems

| Day | Program | What it does | Run it |
|---|---|---|---|
| 15 | LRU cache | Templated cache, O(1) average `get()` and `put()`; doubly linked list for recency plus a hash map from key to node; full cache evicts the back entry; misses return `std::nullopt`; capacity 0 rejected | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o lru_demo && ./lru_demo` |
| 17 | Token bucket rate limiter | Thread-safe bucket: holds up to `capacity` tokens, refills at `rate_per_second`; a request spends one token or more and is rejected at once when the bucket is empty; oversized, zero and negative requests rejected without spending tokens | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o rate_limiter_demo -pthread && ./rate_limiter_demo` |
| 19 | Thread pool | Fixed-size pool; `enqueue()` returns a `std::future`; one mutex and condition variable guard the queue; exceptions travel through the future; shutdown drains queued tasks, then joins every worker | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o thread_pool_demo -pthread && ./thread_pool_demo` |
| 21 | Memory pool | Fixed-size block allocator for one type: pre-allocated chunks carved into equal blocks, handed out from an intrusive free list; `create()` / `destroy()` own construction and destruction; O(1) allocate and deallocate; not thread-safe by design | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o memory_pool_demo && ./memory_pool_demo` |
| 23 | Thread-safe blocking queue | Bounded producer/consumer queue over `std::deque<T>`; two condition variables (`not_full_`, `not_empty_`); `push()` blocks when full, `pop()` blocks when empty; `close()` wakes waiters and lets `pop()` drain what is left; `try_push` / `try_pop` take a timeout; move-only types work | `g++ -std=c++17 -Wall -Wextra -O2 -pthread main.cpp -o queue_demo && ./queue_demo` |
| 25 | Trie with autocomplete | Prefix tree: `insert`, `search` and prefix checks in O(m) for a word of length m; autocomplete walks to the prefix node and collects only that subtree, in lexicographic order, with an optional limit; `erase()` prunes empty nodes but never deletes a node that is still a word ending or a prefix of another word; words are lowercase a-z | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o trie_demo && ./trie_demo` |
| 27 | Huffman coding | Optimal prefix-free compression: shortest codes for the most frequent bytes; tree built with a min-heap; codes packed most-significant-bit first with the bit count tracked so padding is never decoded; handles empty input, a single distinct byte, and all 256 byte values | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o huffman_demo && ./huffman_demo` |
| 29 | Disjoint set union | Union-find with path compression and union by rank: `find()` and `unite()` in amortised O(alpha(n)); `unite()` returns false when the two elements are already in the same set, which is also cycle detection; tracks component sizes and count; demo runs Kruskal's minimum spanning tree (MST weight 11 on the 6-node sample graph) | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o dsu_demo && ./dsu_demo` |
| 31 | Bloom filter | Probabilistic set: O(k) membership, zero false negatives, tunable false-positive rate; sizes itself from the expected count and target rate (9586 bits, 7 hashes for 1000 items at p=0.01); two 64-bit hashes (FNV-1a plus a splitmix64 finalizer) give all k positions by double hashing; reports fill ratio, theoretical rate at current fill, and estimated element count | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o bloom_demo && ./bloom_demo` |
| 33 | Consistent hashing | Keys and nodes hashed onto the same 64-bit ring; a key belongs to the first node clockwise from its hash; adding or removing one node out of N remaps about 1/N of the keys; 150 virtual nodes per physical node smooth the load; a weight lets a bigger machine take a bigger share; `get_nodes` places replicas on distinct physical nodes | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o hash_ring_demo && ./hash_ring_demo` |
| 35 | Lazy segment tree | Range add and range sum in O(log n) each; each node stores its interval sum and a lazy tag for a pending range add, so an update touches O(log n) nodes; out-of-bounds or reversed ranges throw `std::out_of_range` instead of being silently clipped; demo checks a 100,000-operation randomized differential test against a naive array | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o segtree_demo && ./segtree_demo` |
| 37 | Dijkstra shortest paths | Weighted-graph routing with a binary heap and lazy deletion: O((V + E) log V) from one source, path reconstruction, early stop once the target settles, unreachable targets return `std::nullopt`, negative weights rejected at insertion; demo checks a 200x200 grid route and 200 random graphs against Bellman-Ford | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o dijkstra_demo && ./dijkstra_demo` |
| 39 | Aho-Corasick multi-pattern search | Finds every occurrence of many patterns in one scan of the text: O(total pattern length) to build the trie-plus-failure-link automaton, O(n + z) to search n characters and report z matches, so adding patterns does not slow the scan; overlapping matches and patterns that are suffixes of other patterns are reported (longest first at the same end position); duplicate patterns keep separate ids; empty patterns rejected; demo checks the classic he/she/his/hers example and 300 randomized rounds against naive per-pattern search | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o aho_corasick_demo && ./aho_corasick_demo` |
| 41 | Fenwick tree (binary indexed tree) | Prefix sums and point updates both in O(log n), where a plain array makes one of them O(n); O(n) build from a vector; `find_kth` finds the bucket holding the k-th unit of mass by binary lifting (order statistics on a frequency table) and refuses to run while any element is negative; out-of-range access throws; demo checks 50,000 randomized operations and 2,000 `find_kth` lookups against a naive array | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o fenwick_demo && ./fenwick_demo` |
| 43 | Hashed timer wheel | Schedules timeouts in O(1) and cancels them in O(1), where a priority queue pays O(log n) for both; a ring of buckets keyed by `deadline % wheel_size`, time moves only when `advance()` is called, stored deadlines make wraparound past one full turn exact with no round counter; same-deadline timers fire FIFO, zero-delay timers fire on the next `advance()`, callbacks may schedule and cancel (including same-tick timers not yet fired); not thread-safe by design, it belongs to one event-loop thread; demo checks 20,000 randomized timers with random cancels on a 64-bucket wheel against naive (deadline, schedule-order) sorting | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o timer_wheel_demo && ./timer_wheel_demo` |
| 45 | Skip list ordered map | Layered linked lists with random express lanes (promotion probability 1/4, the Redis sorted-set / LevelDB memtable structure): expected O(log n) find, insert, erase and `lower_bound` with no rebalancing rotations, O(n) ordered iteration, about 1.33 pointers per key; heights from a caller-seeded xorshift64* PRNG so tests reproduce; demo checks 50,000 randomized mixed operations against `std::map` and prints the level populations | `g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o skip_list_demo && ./skip_list_demo` |

## How it works

The two halves of the repo work differently, and that is the point
of the streak: one half is tools you run on real files, the other
half is structures you reuse in other programs.

**The Python tools** all follow the same shape: `argparse` for
flags, a `--dry-run` or preview mode wherever the tool changes
anything, a `--json` mode wherever the output is meant for another
program, and an exit code that means something (1 when the secret
scanner or .env linter finds a problem, 1 when the link checker
finds a broken URL, 0 only when the checksum verify matches).
They are careful in the same places: files are hashed in 1 MiB
chunks so a huge file never loads into memory, symlinks are never
followed, unreadable entries are reported as warnings instead of
crashing the run, and destructive actions are soft by default.
The duplicate finder groups by size before hashing, so a unique
size can never be a duplicate and is never read twice. The backup
tool checks size and mtime first and only hashes files whose size
or mtime moved, so a second run over an unchanged tree copies
nothing. The file watcher confirms a change by hash, not just by
mtime, so touching a file without changing it triggers nothing.
The log analyzer and the CSV profiler both count malformed input
instead of failing on it: a bad log line is counted and skipped,
a ragged CSV row is counted and padded so profiling can continue,
and a column only earns a type when every non-null value parses
as that type.

**The C++ programs** are each one header (`.hpp`) plus a
`main.cpp` demo. The header holds the structure; the demo holds
the checks. The pattern repeats: a hash map plus a linked list
for the LRU cache, a token count plus a timestamp for the rate
limiter (refill is lazy, computed from elapsed wall-clock time,
so there is no background thread), a mutex plus a condition
variable for the thread pool and the blocking queue, an intrusive
free list for the memory pool, a fixed array of 26 child pointers
per node for the trie, a min-heap merge for the Huffman tree, path
compression plus union by rank for the disjoint set, double
hashing for the Bloom filter and the hash ring, lazy tags for
the segment tree, and a ring of deadline buckets for the timer
wheel. Where a structure is meant to be shared across
threads it says so and guards its state with one mutex (rate
limiter, blocking queue); where it is not thread-safe it says so
too (LRU cache, memory pool), instead of pretending.

Example output, as recorded in the repo for the Day 27 Huffman
demo:

```
Original: 408 bits, encoded: 200 bits, saved: 51%
Average code length: 3.92157 bits/symbol, entropy: 3.88823 bits/symbol
Skewed text "aaaaaaaaaabbbbbbbbcccccddddeeff": 248 bits -> 74 bits (70% saved)
All Huffman coding checks passed.
```

And for the Day 33 consistent hashing demo:

```
node-a holds 30.0333% of keys
node-b holds 37.1933% of keys
node-c holds 32.7733% of keys
node-d joined: 27.14% of keys remapped
node-b left: its 7810 keys moved, all others stayed
weight-2 node holds 64.3933% of keys
All consistent hashing checks passed.
```

## Build and run

No build system, no dependencies to install, no package manager
step. Clone the repo, go into one day's folder, and run that
program. Each folder is self-contained.

Python (any day 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42, 44, 46):

```
cd day-18-disk-usage
python3 diskusage.py ~/Downloads --top 10
```

C++ (any day 15, 17, 19, 21, 23, 25, 27, 29, 31, 33, 35, 37, 39, 41, 43, 45):

```
cd day-15-lru-cache
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o lru_demo
./lru_demo
```

Add `-pthread` for the programs that use threads: days 17, 19
and 23. The exact command for each program is in its row of the
tables above and in the comment header of its `main.cpp`.

Two warnings before you run the tools that change things: the
file organizer moves real files (run `--dry-run` first, and know
that `--undo` reverses the last run from the `.organizer_undo.json`
log), and the duplicate finder's `--delete` moves duplicates to
trash instead of deleting them outright, but only after you
confirm. The backup tool's `--delete` prunes backup files whose
source file is gone. Read the flag list for a tool with `--help`
before pointing it at a folder you care about.

## Requirements

- Python 3 (standard library only; no `pip install` step for any
  Python program in this repo)
- g++ with C++17 support (for the C++ programs; `-pthread` for
  days 17, 19 and 23)
- A terminal. There is no GUI, no web server and nothing to
  configure. The link checker (Day 26) and URL-dependent parts
  need network access to the URLs you give them; everything else
  runs fully offline on local files.
