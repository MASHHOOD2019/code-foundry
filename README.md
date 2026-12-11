# code-foundry

The daily coding streak continues here. One small, real program
every day, picking up at Day 14 (Days 1-13 live in cpp-foundry and
py-foundry). No filler commits, no empty files.

## Day 14 - Smart File Organizer (Python)

`day-14-file-organizer/organizer.py`

Sorts the loose files in a folder into category subfolders by
extension: Images, Documents, Audio, Video, Archives, Code, and
Other for anything unrecognized. It never overwrites: a name that
is already taken gets `_1`, `_2`, and so on appended. Every move is
recorded in a JSON undo log (`.organizer_undo.json`), so a run can
be fully reversed with `--undo`. Preview everything first with
`--dry-run`, and add `--recursive` to also sort files inside
subfolders. Stdlib only, no dependencies.

How to run:

```
python3 organizer.py ~/Downloads
python3 organizer.py ~/Downloads --dry-run
python3 organizer.py ~/Downloads --recursive
python3 organizer.py ~/Downloads --undo
```

Example:

```
moved: backup.zip -> Archives/backup.zip
moved: notes.txt -> Documents/notes.txt
moved: photo.jpg -> Images/photo.jpg
moved: song.mp3 -> Audio/song.mp3

Organized 4 file(s):
  Archives: 1
  Audio: 1
  Documents: 1
  Images: 1
```

## Day 15 - LRU Cache (C++)

`day-15-lru-cache/lru_cache.hpp` and `main.cpp`

A templated least-recently-used cache with O(1) average `get()` and
`put()`: a doubly linked list keeps entries ordered by recency (front
is most recently used, back is least recently used) and an unordered
map from key to list node makes every lookup constant time. A full
cache evicts the back entry in O(1). Updating an existing key
refreshes its value and its recency, misses return `std::nullopt`,
and capacity 0 is rejected at construction. No thread safety by
design; wrap calls in a mutex if shared across threads. The demo in
`main.cpp` verifies eviction order, updates, misses, and the
capacity guard with assertions.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o lru_demo
./lru_demo
```

Example:

```
All LRU cache checks passed (capacity 3, eviction + update + miss behaviour verified).
```

## Day 16 - Duplicate File Finder (Python)

`day-16-duplicate-finder/dupfind.py`

Scans a directory tree and reports files with identical content, so
wasted disk space can be reclaimed safely. It is fast on big trees:
files are grouped by size first (a unique size cannot be a
duplicate), then a small first-chunk hash filters the rest, and only
the survivors get a full SHA-256 hash. `--delete` moves duplicates
to a trash folder instead of deleting them outright, keeping the
newest copy in each group, and `--restore` puts them back from the
manifest. `--dry-run` previews everything, `--min-size` skips small
files, and `--json` writes a machine-readable report. Stdlib only,
no dependencies.

How to run:

```
python3 dupfind.py ~/Downloads
python3 dupfind.py ~/Photos --min-size 1M --json report.json
python3 dupfind.py ~/Downloads --dry-run --delete
python3 dupfind.py ~/Downloads --delete --yes
python3 dupfind.py ~/Downloads --restore
```

Example:

```
Scanned 6 file(s) in /tmp/duptest

Group 1 (3 copies, 5.9 KB each):
  keep: /tmp/duptest/c.txt
  dup:  /tmp/duptest/sub/b.txt
  dup:  /tmp/duptest/a.txt

2 duplicate group(s), 3 extra file(s), 11.7 KB reclaimable.
```

## Day 17 - Token Bucket Rate Limiter (C++)

`day-17-rate-limiter/rate_limiter.hpp` and `main.cpp`

A thread-safe token bucket rate limiter: the bucket holds up to
`capacity` tokens and refills continuously at `rate_per_second`
tokens per second. Each request spends one token (or more); when the
bucket is empty the request is rejected immediately instead of
queueing, so a burst can never overwhelm the downstream service.
Every acquire is O(1) time and O(1) memory, and a single mutex
guards all state, so the limiter is safe to share across threads.
Oversized, zero, and negative requests are rejected without spending
tokens, and fractional rates are supported.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o rate_limiter_demo -pthread
./rate_limiter_demo
```

Example:

```
Burst check passed: 5 allowed, 6th rejected.
Refill check passed: 2 tokens back after ~200 ms.
Validation check passed: bad requests rejected.
Concurrency check passed: exactly 10 of 400 requests granted across 8 threads.
Sustained-rate check passed: 19 requests in 1 s at 20 tokens/sec.
All rate limiter checks passed.
```

## Day 18 - Disk Usage Analyzer (Python)

`day-18-disk-usage/diskusage.py`

Answers "where did my disk space go?" for any folder: one walk of
the tree totals the size of every directory and reports the largest
files and the largest subdirectories, with a bar chart so the hogs
are obvious at a glance. Directory totals are exact, each file's
size is added to every ancestor up to the scanned root. Hidden
files are skipped by default (`--all` includes them), symlinks are
never followed, and unreadable entries are reported as warnings
instead of crashing the run. `--top` limits the lists, `--depth`
limits how deep the directory breakdown goes, `--min-size` (e.g.
10K, 2M, 1G) hides small files, `--exclude` drops paths matching
glob patterns, `--bytes` shows raw byte counts, and `--json`
writes the full report as JSON. Stdlib only, no dependencies.

How to run:

```
python3 diskusage.py ~/Downloads
python3 diskusage.py ~/Projects --top 10 --depth 2
python3 diskusage.py ~/Photos --min-size 10M --json report.json
python3 diskusage.py . --exclude "*.log" --exclude "node_modules"
```

Example:

```
Disk usage for /tmp/dutest
Total: 26.4 KB in 5 file(s), 4 directorie(s)

Largest files:
     8.8 KB  #############---------------------------  /tmp/dutest/logs/e.log
     7.8 KB  ###########-----------------------------  /tmp/dutest/sub/c.bin

Largest directories (depth <= 1):
     9.8 KB  ##############--------------------------  /tmp/dutest/sub
     8.8 KB  #############---------------------------  /tmp/dutest/logs
```

## Day 19 - Thread Pool (C++)

`day-19-thread-pool/thread_pool.hpp` and `main.cpp`

A fixed-size thread pool: submit work with `enqueue()` and get a
`std::future` for the result. One mutex and condition variable guard
the task queue; workers sleep while it is empty and wake on notify.
`enqueue` is O(1) amortised, and exceptions thrown by a task travel
through its future instead of killing the worker. Shutdown is
graceful: the destructor stops accepting new work, lets already-queued
tasks finish, then joins every worker, so no submitted task is ever
dropped. Reuse the same pool for many short jobs instead of paying a
thread-spawn cost per job.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o thread_pool_demo -pthread
./thread_pool_demo
```

Example:

```
Parallel sum check passed: 1..1000 = 500500.
Exception check passed: error reached the caller, pool kept working.
Shutdown check passed: all 20 queued tasks ran before join.
Arguments check passed: enqueue(a, b) returned 42, void task ran.
All thread pool checks passed.
```

## Day 20 - Incremental Backup (Python)

`day-20-incremental-backup/backup.py`

Copies a folder to a backup destination, but only copies files that
are new or changed since the last run. Change detection is
content-based: size and mtime are checked first, and only files
whose size or mtime moved get a SHA-256 hash, so a second run over
an unchanged tree copies nothing and finishes fast. A JSON manifest
(`.backup_manifest.json`) in the destination records every backed-up
file's size, mtime, and hash, so later runs know what changed.
`--verify` re-hashes the backup and reports mismatches or missing
files, `--delete` prunes backup files whose source file is gone,
`--exclude` skips paths matching a glob, and `--dry-run` previews
everything first. Symlinks are never followed and unreadable files
are reported as warnings instead of aborting the run. Stdlib only,
no dependencies.

How to run:

```
python3 backup.py ~/Projects ~/Backups/projects
python3 backup.py ~/Projects ~/Backups/projects --dry-run
python3 backup.py ~/Projects ~/Backups/projects --delete
python3 backup.py ~/Projects ~/Backups/projects --verify
python3 backup.py ~/Projects ~/Backups/projects --exclude "*.log" --exclude "__pycache__"
```

Example:

```
copy: a.txt (12 B)
copy: big.bin (4.9 KB)
copy: sub/b.txt (9 B)

Copied 3 file(s) (4.9 KB), skipped 0 unchanged file(s).

Copied 0 file(s) (0 B), skipped 3 unchanged file(s).
Verified 3 file(s): 0 mismatched, 0 missing.
```

## Day 21 - Memory Pool (C++)

`day-21-memory-pool/memory_pool.hpp` and `main.cpp`

A fixed-size block allocator for one object type: it pre-allocates
large chunks, carves them into equal-size blocks and hands them out
from an intrusive free list, so `allocate()` and `deallocate()` are
O(1) pointer operations with no system call on the hot path. Each
block is sized to hold a `T` or the free-list pointer, whichever is
larger, and rounded up to `alignof(T)` so every block start stays
properly aligned for placement-new. `create()` / `destroy()` wrap
construction and destruction, so the pool owns both memory and
lifetime, and freeing a block returns it to the head of the list so
it is reused by the next allocation. A new chunk is grown only when
the free list is empty; the destructor releases all chunks. Not
thread-safe by design, no lock on the hot path: give each thread its
own pool or guard it with a mutex. The demo verifies values,
alignment, address reuse of a freed block, growth across 3 chunks
for 40 allocations, and that `destroy()` runs the destructor.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o memory_pool_demo
./memory_pool_demo
```

Example:

```
Allocate + values + alignment check passed.
Free-block reuse check passed: freed address handed out again.
Chunk growth check passed: 40 allocations over 3 chunks, all values intact, all blocks returned.
Destructor check passed: destroy() runs the destructor.
All memory pool checks passed.
```

## Day 22 - Secret Scanner (Python)

`day-22-secret-scanner/secretscan.py`

Scans a directory tree for secrets that should never be committed:
AWS keys, GitHub and Slack tokens, Stripe keys, Google API keys,
JWTs, private key headers, and password-like assignments with
suspicious values. A Shannon-entropy check catches long
random-looking values assigned to a secret-like name even when no
fixed pattern matches. Findings never print the secret itself: only
the first 3 and last 2 characters are shown, so the report is safe
to paste into a ticket or a build log. Placeholders such as
`changeme` and `your_api_key` are ignored; `.git`,
`__pycache__`, `node_modules`, binary files, and files over 1 MiB
are skipped; `.secretscanignore` globs and `--allowlist` regexes
cover known fixtures; and a line ending in `# secretscan:ignore`
is suppressed. It exits 1 when it finds anything, so it works as a
pre-commit check or a CI gate, and `--json` prints machine-readable
output. Stdlib only, no dependencies.

How to run:

```
python3 secretscan.py ~/Projects/my-app
python3 secretscan.py ~/Projects/my-app --json
python3 secretscan.py ~/Projects/my-app --exclude "*.min.js" --allowlist allowlist.txt
```

Example:

```
config.py:1 [high] aws-access-key: AKI***************LE
config.py:3 [high] github-token: ghp***************************GH
sub/keys.txt:5 [medium] generic-secret-assignment: X9$***************1p

Scanned 5 file(s), skipped 0.
Found 7 potential secret(s). Rotate any real credentials before committing.
```

## Day 23 - Thread-Safe Blocking Queue (C++)

`day-23-thread-safe-queue/blocking_queue.hpp` and `main.cpp`

A bounded, thread-safe producer/consumer queue: the workhorse behind
thread-pool task queues, log pipelines, and message brokers' in-memory
buffers. A `std::deque<T>` holds the items under one mutex, with two
condition variables separating the wait conditions (`not_full_` for
producers, `not_empty_` for consumers), so a push only wakes
consumers and a pop only wakes producers. The bounded capacity gives
backpressure instead of letting an unbounded queue grow until the
process runs out of memory; `push()` blocks when full and `pop()`
blocks when empty. `close()` wakes every waiter, refuses further
pushes, and lets `pop()` drain the remaining items before returning
`false`, so consumers loop on "pop until false" and no thread is ever
left parked on a dead queue. `try_push`/`try_pop` take a timeout for
callers that need to poll or give up, and perfect-forwarding
`emplace`/`push` keep move-only types such as `unique_ptr` working.
All operations are O(1) amortized plus one mutex acquisition. The demo
in `main.cpp` verifies FIFO order, timeout behaviour on full/empty
queues, close/drain shutdown, move-only items, and a 4-producer /
4-consumer run in which all 10,000 items arrive exactly once.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 -pthread main.cpp -o queue_demo
./queue_demo
```

Example:

```
FIFO order check passed.
Timeout check passed: try_push waited 50ms on a full queue, try_pop timed out on an empty one.
Close check passed: blocked waiter woke, queued items drained, later pushes refused.
Move-only check passed: unique_ptr<int> round-tripped.
Producer/consumer check passed: 4 consumers took all 10000 items from 4 producers exactly once (sum 49995000 matches 0..9999).
All blocking queue checks passed.
```

## Day 24 - Access Log Analyzer (Python)

`day-24-log-analyzer/logalyzer.py`

Reads an Apache or Nginx access log in combined log format and
answers the questions every site owner asks first: who is hitting
the site, what is failing, and what is suspicious. It reports
total requests, unique visitors and bytes served, status codes
individually and by class (2xx / 3xx / 4xx / 5xx), the error rate,
the busiest hour, top client IPs, and the most-requested endpoints
with query strings stripped so `/search?q=a` and `/search?q=b`
count as one endpoint. It also lists the most-requested missing
pages (404s), which usually point at broken links or probing, and
separates known bots from real browsers by user agent. Lines that
do not match the combined format are counted and reported instead
of crashing the run. `--ip`, `--since` and `--until` filter the
report, `--errors` prints the raw error lines, and `--json` writes
a machine-readable report. Stdlib only, no dependencies.

How to run:

```
python3 logalyzer.py /var/log/nginx/access.log
python3 logalyzer.py access.log --top 5 --errors
python3 logalyzer.py access.log --ip 203.0.113.10
python3 logalyzer.py access.log --since 2026-11-20 --until 2026-11-27 --json
```

Example:

```
Requests: 9 from 3 unique IP(s)
Data served: 10.9 KB
Malformed lines skipped: 1

Status codes:
  200: 4 (44.4%)
  301: 1 (11.1%)
  304: 1 (11.1%)
  404: 2 (22.2%)
  500: 1 (11.1%)
By class: 2xx 4, 3xx 2, 4xx 2, 5xx 1
Error rate: 33.3% (3 of 9)
Busiest hour: 09:00 with 4 requests

Top 3 IPs:
       5  203.0.113.10
       2  198.51.100.7
       2  192.0.2.44

Top 3 endpoints:
       2  /pricing
       2  /
       1  /nonexistent-page

Top 3 missing pages (404):
       1  /nonexistent-page
       1  /wp-admin

Bot traffic: 3 requests (33.3%)
```

## Day 25 - Trie with Autocomplete (C++)

`day-25-trie/trie.hpp` and `main.cpp`

A prefix tree (trie): each edge is one character and each node marks
whether a word ends there, so `insert`, `search`, and prefix checks
all run in O(m) time for a word of length m, no matter how many words
are stored. Autocomplete walks to the prefix node in O(m) and then
collects words from that subtree only, in lexicographic order, so it
never scans the whole dictionary; an optional limit caps the number
of suggestions returned. `erase()` removes a word and prunes nodes
that are left empty, but never deletes a node that is still a word
ending or a prefix of another word. Children live in a fixed
`std::array<std::unique_ptr<Node>, 26>`, so a lookup is a single
index operation and memory is owned by the tree. Words are stored
lowercase a-z, input is normalized case-insensitively, and empty or
non-letter words are rejected. The demo in `main.cpp` verifies
insert/search/size, duplicate and invalid-word rejection, prefix
checks, lexicographic autocomplete with a limit, and erase including
removing a word that is a prefix of other words.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o trie_demo
./trie_demo
```

Example:

```
Autocomplete results:
  "car" -> car card care careful cart
  "ca" -> car card care careful cart cat catch
  "app" -> apple application apply
  "z" ->
All trie checks passed (8 words left in the trie).
```

## Day 26 - Link Checker (Python)

`day-26-link-checker/linkcheck.py`

Checks a list of URLs and reports which are alive, which redirect,
and which are broken, so a docs site, README, or sitemap can be
audited before a release. URLs come from the command line or a file
(`--file urls.txt`, one per line, `#` comments allowed, a missing
scheme defaults to `https://`). Checks run concurrently in a thread
pool (`--workers`, default 10) and results print in the order the
URLs were given.

Each URL is checked with HEAD first so no page body is downloaded;
servers that refuse HEAD (405/501) fall back to a GET that reads at
most 1 KiB. Redirects are followed manually, one hop at a time, so
the full chain is recorded and loops or chains longer than
`--max-redirects` are reported instead of ending somewhere
unexpected. Transient failures (timeouts, connection errors, 5xx)
are retried with exponential backoff; 4xx responses are final,
because retrying a 404 never makes it a 200. DNS, TLS, timeout,
and redirect errors are reported as request errors with the reason
attached. The exit code is 1 when any URL is broken, 0 otherwise,
so it slots straight into CI, and `--json report.json` writes a
machine-readable report. Stdlib only, no dependencies.

How to run:

```
python3 linkcheck.py https://example.com https://example.com/missing
python3 linkcheck.py --file urls.txt --workers 20 --json report.json
```

Example:

```
OK     200     519ms  https://example.com
OK     200     696ms  https://httpbin.org/redirect/2  ->  https://httpbin.org/relative-redirect/1 -> https://httpbin.org/get
FAIL   404     752ms  https://httpbin.org/status/404
FAIL   500     773ms  https://httpbin.org/status/500
ERROR ----     151ms  https://nonexistent.invalid  (RemoteDisconnected: Remote end closed connection without response)

Summary: 5 checked in 2.0s, 2 OK, 1 client error, 1 server error, 1 request error.
Broken: 3 URL(s):
  - https://httpbin.org/status/404 (HTTP 404)
  - https://httpbin.org/status/500 (HTTP 500)
  - https://nonexistent.invalid (RemoteDisconnected: Remote end closed connection without response)
Slowest: https://httpbin.org/status/500 (773ms)
```

## Day 27 - Huffman Coding (C++)

`day-27-huffman-coding/huffman.hpp` and `main.cpp`

Optimal prefix-free lossless compression, the algorithm behind ZIP,
PNG, and gzip's DEFLATE stage: the tree gives the shortest bit codes
to the most frequent bytes, so skewed data shrinks a lot. Building
the tree is O(n + k log k) for n input bytes and k distinct symbols
(one counting pass, then a min-heap merges the two rarest nodes until
one root is left); encoding and decoding are both O(n). The code is
prefix-free by construction, so decoding never needs a separator or
lookahead, and the average code length is provably minimal among all
prefix codes for the same frequencies, landing within 1 bit of the
Shannon entropy. Codes pack into bytes most-significant-bit first, and
the bit count is tracked so the last byte's padding is never decoded.
Edge cases are handled: empty input, a single distinct byte (code
"0", one bit each), and all 256 byte values; encoding a byte outside
the code table throws instead of silently corrupting the output.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o huffman_demo
./huffman_demo
```

Example:

```
Round-trip check passed.

Huffman codes for "this is an example of huffman coding in c plus plus":
  ' ': 00
  'a': 0101
  'c': 10110
  'd': 110000
  'e': 10111
  'f': 0110
  'g': 110001
  'h': 10100
  'i': 1101
  'l': 0111
  'm': 10101
  'n': 1110
  'o': 0100
  'p': 1000
  's': 1111
  't': 110010
  'u': 1001
  'x': 110011

Original: 408 bits, encoded: 200 bits, saved: 51%
Average code length: 3.92157 bits/symbol, entropy: 3.88823 bits/symbol
Compression beats raw bytes check passed.
Average length within 1 bit of entropy check passed.
Prefix-free codes check passed.
Frequent symbols get the shortest codes check passed.
Skewed round-trip check passed.
Skewed text "aaaaaaaaaabbbbbbbbcccccddddeeff": 248 bits -> 74 bits (70% saved)
Skewed text saves over 60% check passed.
Single-symbol round-trip check passed.
Single symbol gets code "0" check passed.
Single-symbol uses 1 bit each check passed.
Empty build is empty check passed.
Empty round-trip check passed.
All 256 byte values round-trip check passed.
Full 256-symbol alphabet check passed.
Unknown byte rejected check passed.
All Huffman coding checks passed.
```

## Day 28 - .env Linter (Python)

`day-28-env-linter/envlint.py`

Lints `.env` files before they break a deploy: duplicate keys,
invalid key names, bare lines with no `=`, unclosed quotes,
empty values, unquoted values with spaces, lowercase keys,
placeholder secrets (`changeme`, `TODO`, `your-api-key-here`),
`${VAR}` references that resolve to nothing, and drift from a
`.env.example` template (keys the template requires but the file
is missing, and keys the file has that the template never heard
of). Parsing follows the common dotenv rules: `export KEY=VALUE`
is accepted, values may be unquoted, single-quoted (literal) or
double-quoted (with `\n`, `\t`, `\"`, `\\`, `\$` escapes), and
double-quoted values may span lines; a `#` preceded by whitespace
starts a comment in unquoted values. The exit code is 1 when any
error is found, 0 otherwise, and `--strict` also fails on
warnings, so it slots straight into CI. `--json report.json`
writes a machine-readable report. Stdlib only, no dependencies.

How to run:

```
python3 envlint.py .env
python3 envlint.py .env --example .env.example --strict
python3 envlint.py app.env worker.env --json report.json
```

Example:

```
.env:2: warning: W002: unquoted value for 'APP_NAME' contains whitespace; quote it if the spaces are part of the value
.env:3: error: E003: duplicate key 'APP_NAME'; first defined on line 2, the later value wins at load time
.env:4: error: E002: invalid key name '1BAD'; keys must match [A-Za-z_][A-Za-z0-9_]*
.env:6: warning: W001: empty value for 'EMPTY_KEY'
.env:7: warning: W003: lowercase key 'lower_key'; convention is UPPER_SNAKE_CASE
.env:8: warning: W005: 'API_KEY' still holds a placeholder value 'changeme'; fill in the real secret
.env:9: warning: W004: 'CALLBACK_URL' references ${MISSING_HOST} which is not defined in this file, an earlier file, or the environment
.env:10: error: E001: no '=' on this line: 'BARELINE'
.env:11: warning: W007: single-quoted value for 'SINGLE' contains a literal \n or \t; escapes are not expanded in single quotes
.env:12: error: E004: unclosed double quote for 'UNCLOSED'; value runs to end of file
1 file(s) checked, 4 error(s), 7 warning(s).
```

## Day 29 - Disjoint Set Union (C++)

`day-29-disjoint-set/disjoint_set.hpp` and `main.cpp`

A union-find data structure with path compression and union by
rank: `find()` and `unite()` run in amortized O(alpha(n)) time,
where alpha is the inverse Ackermann function, effectively
constant for any realistic input. `unite()` returns false when
the two elements are already in the same set, which doubles as
cycle detection for graph edges. It also tracks component sizes
and the live component count, and throws `std::out_of_range`
on an invalid index. The demo in `main.cpp` verifies union/find
behaviour, transitivity, self-unions, the bounds check, cycle
detection, and Kruskal's minimum spanning tree: O(E log E),
dominated by sorting the edges. On the 6-node sample graph the
MST weight is 11, and a disconnected graph correctly reports
that no spanning tree exists.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o dsu_demo
./dsu_demo
```

Example:

```
All Disjoint Set checks passed (union/find, cycle detection, Kruskal MST weight 11).
```

## Day 30 - Checksum Manifest Tool (Python)

`day-30-checksum/checksum.py`

Creates a SHA-256 manifest of every file under a directory, then
verifies the tree against it later, so a changed, missing, or
unexpectedly new file is caught after a backup, a download, or a
deploy. The manifest is plain `sha256sum` format, one line per
file (`<hex digest><two spaces><relative/path>`), so GNU
`sha256sum -c` works on it too. The algorithm is detected from
the digest length on verify, so sha256, sha512, and md5 manifests
all verify without extra flags. Files are hashed in parallel
with a thread pool and read in 1 MiB chunks, so multi-gigabyte
trees stay fast without loading anything whole into memory.
`--exclude` skips patterns (for example `*.log` or `.git/*`),
symlinks are skipped unless `--follow-symlinks` is given, and
the manifest never hashes itself. Verify reports each file as
OK, FAILED, MISSING, or NEW, and exits 0 only when everything
matches (1 for a mismatch, 2 for bad usage or an unreadable
manifest). Stdlib only, no dependencies.

How to run:

```
python3 checksum.py create ~/project -o checksums.sha256
python3 checksum.py create ~/project -o checksums.sha256 --exclude '*.log'
python3 checksum.py verify -m checksums.sha256 --root ~/project
python3 checksum.py verify -m checksums.sha256 --root ~/project --quiet
```

Example:

```
$ python3 checksum.py create project -o manifest.sha256 --exclude '*.log'
wrote 4 entries (5242931 bytes, sha256) to manifest.sha256
skipped 1 symlink(s)/special file(s)

$ python3 checksum.py verify -m manifest.sha256 --root project
OK       big.dat
OK       docs/blob.bin
OK       readme.txt
OK       src/app.py
4 checked, 4 hashed: 4 OK, 0 failed, 0 missing, 0 new
```

## Day 31 - Bloom Filter (C++)

`day-31-bloom-filter/bloom_filter.hpp` and `main.cpp`

A space-efficient probabilistic set: membership is O(k) time and
O(m) bits, with zero false negatives and a tunable false-positive
rate. The filter sizes itself from the expected element count and
the target rate, m = -(n ln p) / (ln 2)^2 bits and k = (m / n) ln 2
hash functions, and derives all k positions from two independent
64-bit hashes (FNV-1a plus a splitmix64 finalizer) with the
Kirsch-Mitzenmacher double-hashing scheme, so k positions cost
only two hash evaluations. It also reports its fill ratio, the
theoretical false-positive rate at the current fill, and an
estimated element count from the number of set bits. Invalid
construction (zero expected items, or a rate outside (0, 1)) is
rejected. The demo verifies the optimal sizing (9586 bits, 7
hashes for 1000 items at p=0.01), checks 1000 inserted keys with
no false negatives, and measures a real false-positive rate of
exactly 1.00% over 10000 unseen keys.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o bloom_demo
./bloom_demo
```

Example:

```
filter: 9586 bits, 7 hash functions for 1000 items at p=0.01
measured false-positive rate: 0.01 (100/10000 probes)
theoretical rate at this fill: 0.0100345
estimated element count: 1006.69
All Bloom filter checks passed.
```

## Day 32 - File Watcher (Python)

`day-32-file-watcher/watchrun.py`

An `entr`-style watcher: poll files and directories and run a
command whenever something is created, modified, or deleted.
Re-run tests on save, rebuild a site when sources change, or
restart a dev server. Changes are detected by file size plus a
SHA-256 content hash, so a bare `touch` (new mtime, same content)
never triggers a run, and rapid bursts of saves collapse into
one run after the debounce window goes quiet. Directories are
watched recursively; `.git`, `__pycache__`, `.venv` and
`node_modules` are skipped by default, with extra fnmatch
patterns via `--exclude`. Supports `--once`, `--clear`,
`--quiet`, and `--timeout`. Stdlib only, no dependencies.

How to run:

```
python3 watchrun.py src tests -- python -m pytest -q
python3 watchrun.py src --debounce 1.0 -- npm run build
python3 watchrun.py main.py --once -- echo changed
```

Example:

```
watching 1 file(s) in /tmp/demo/src (poll 0.2s, debounce 0.3s)
press Ctrl-C to stop
[04:44:27] change:  modified  /tmp/demo/src/app.py
[04:44:27] running: sh -c 'echo RAN >> runs.txt'
[04:44:27] command exited 0
```

## Day 33 - Consistent Hashing (C++)

`day-33-consistent-hashing/consistent_hash.hpp` and `main.cpp`

The routing scheme behind Dynamo, Cassandra, and memcached
client libraries: nodes and keys are hashed onto the same
64-bit ring, and a key belongs to the first node clockwise
from its hash. Adding or removing one node out of N remaps
only about 1/N of the keys, instead of nearly all of them the
way `hash(key) % N` does. Each physical node owns 150 virtual
nodes scattered around the ring, which smooths the load
distribution, and a weight lets a bigger machine take a
proportionally bigger share. Hashing is FNV-1a finished with
the splitmix64 finalizer, so similar vnode names scatter
evenly instead of clustering. Lookup is O(log V) in the total
vnode count, and `get_nodes` walks clockwise to place replicas
on distinct physical nodes. The demo routes 30000 keys over
three nodes (30.0% / 37.2% / 32.8%), shows a fourth node
joining remaps just 27.1% of keys with every moved key landing
on the new node, a node leaving moves only its own keys, and
a weight-2 node takes 64.4% against a weight-1 node's share.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o hash_ring_demo
./hash_ring_demo
```

Example:

```
node-a holds 30.0333% of keys
node-b holds 37.1933% of keys
node-c holds 32.7733% of keys
node-d joined: 27.14% of keys remapped
node-b left: its 7810 keys moved, all others stayed
weight-2 node holds 64.3933% of keys
All consistent hashing checks passed.
```

## Day 34 - CSV Profiler (Python)

`day-34-csv-profiler/csvprofile.py`

Profiles a CSV or TSV file before you trust it: row and column
counts, ragged rows (wrong number of fields) and exact duplicate
rows, then for every column the inferred type (integer, float,
boolean, date, or string), null count and percentage, distinct
count, most common values, and the stats that fit the type:
min/max/mean/median/stdev for numbers, min/max for dates, length
range for strings. The delimiter is sniffed unless `--delimiter`
is given, common null spellings (`NA`, `N/A`, `null`, `none`,
`nan`, empty) count as missing, and a column only earns a type
when every non-null value parses as that type, so one stray
`unknown` in a numeric column downgrades it to string instead of
being silently dropped. `--columns` profiles a subset,
`--no-header` treats the first row as data, `--top` caps the
most-common list, and `--json` writes a machine-readable report.
Stdlib only, no dependencies.

How to run:

```
python3 csvprofile.py data.csv
python3 csvprofile.py data.tsv --top 3
python3 csvprofile.py export.csv --columns id,amount,created_at
python3 csvprofile.py raw.csv --no-header --json report.json
```

Example:

```
/tmp/csvtest/orders.csv: 6 row(s), 6 column(s), delimiter ','
ragged rows: 1, duplicate rows: 1

id (integer)
  nulls: 0 (0.0%), distinct: 5
  min 1, max 5, mean 2.8333, median 2.5, stdev 1.3437
  top: 2 x2, 1 x1

amount (float)
  nulls: 1 (16.7%), distinct: 3
  min 850.0, max 2400.75, mean 1300.35, median 1200.5, stdev 572.0927
  top: 1200.50 x2, 850.00 x2

paid (boolean)
  nulls: 0 (0.0%), distinct: 2
  top: true x4, false x2

created_at (date)
  nulls: 0 (0.0%), distinct: 5
  range: 2026-11-01 .. 2026-11-09
  top: 2026-11-03 x2, 2026-11-01 x1
```

## Day 35 - Lazy Segment Tree (C++)

`day-35-segment-tree/segment_tree.hpp` and `main.cpp`

Range add and range sum over an array in O(log n) each, the structure
behind range aggregates in databases, time-series engines, and game
leaderboards. Each node stores the sum of its interval, and a lazy
tag records a pending range add, so an update touches only O(log n)
nodes instead of rewriting every element; a query or update that
only partly overlaps a node pushes the tag down first. The tree is
built in O(n), stores sums and tags in flat arrays, and rejects
out-of-bounds or reversed ranges with `std::out_of_range` instead of
silently clipping them. The demo covers the edge cases (empty tree,
single element, full-range updates that only tag the root), a
hand-worked example, a 100000-operation randomized differential test
against a naive array, and a leaderboard workload: 100000 players,
20000 range bonuses, total 3340532825, exact.

How to run:

```
g++ -std=c++17 -Wall -Wextra -O2 main.cpp -o segtree_demo
./segtree_demo
```

Example:

```
fuzz: 33334 range adds, 66666 range sums, all matched the naive array
leaderboard total after 20000 bonuses: 3340532825
All segment tree checks passed.
```
