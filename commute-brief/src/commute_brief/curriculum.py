"""Built-in high-rigor CS, DSA/CP, and SWE/ML interview study curriculum.

Every unit is authored for deep conceptual mastery on a 40-minute morning commute:
- 6 Book Chapter Deep-Dives (~18-20 min each)
- 6 DSA & Competitive Programming Patterns (~12 min each, Python 3 + C++17 templates)
- 6 SWE & AI/ML Interview Cracking Drills (~7-8 min each)
"""

from __future__ import annotations

from commute_brief.models import QA, StudyUnit

BOOK_CHAPTERS: list[StudyUnit] = [
    StudyUnit(
        id="book-ostep-vm-paging-tlb",
        track="Systems & OS",
        kind="book_chapter",
        title="Virtual Memory: Multi-Level Page Tables & TLB Misses",
        source_book="OSTEP — Operating Systems: Three Easy Pieces (Ch. 18–20)",
        estimated_minutes=20,
        intuition=(
            "Every process believes it owns a clean, contiguous 48-bit virtual address space, "
            "even while physical RAM is fragmented across dozens of processes. Paging chops both "
            "virtual and physical memory into fixed 4 KiB frames so there is zero external "
            "fragmentation—but a naive linear page table for a 48-bit address space would consume "
            "hundreds of gigabytes per process. Multi-level (radix-tree) page tables solve space "
            "by omitting unallocated branches, while the TLB (a tiny, ultra-fast hardware cache of "
            "VPN→PFN translations) rescues speed so 99%+ of memory accesses avoid a 4-hop page-table walk."
        ),
        core_concepts=[
            "Virtual Address Decomposition (x86-64 4-level paging): 48-bit VA splits into [9b PGD | 9b PUD | 9b PMD | 9b PTE | 12b offset]. Each level holds 512 entries × 8 bytes = 4 KiB (fits exactly one page).",
            "Page Table Entry (PTE) bits: Present (P), Read/Write (R/W), User/Supervisor (U/S), Accessed (A), Dirty (D), No-Execute (NX). Dirty bit drives write-back on page eviction; Accessed bit feeds approximate-LRU (Clock algorithm).",
            "TLB Hit vs. Miss Cost: A TLB hit resolves in ~1–2 cycles in parallel with L1 cache indexing (VIPT). A TLB miss triggers a hardware page-table walker (x86-64) or software trap (MIPS) costing up to 4 memory references + potential cache misses.",
            "Context Switch & ASID/PCID: Flushing the entire TLB on every context switch destroys locality. Modern CPUs tag TLB entries with an Address Space Identifier (PCID on x86-64, ASID on ARM) so multiple processes coexist in the TLB.",
            "TLB Reach & Huge Pages: With 64 L1 dTLB entries × 4 KiB = 256 KiB reach. A 100 MiB hash table thrashes the TLB even if it fits in RAM. 2 MiB Transparent Huge Pages expand TLB reach 512×, cutting dTLB misses dramatically in databases and ML tensors.",
        ],
        ascii_diagram=(
            "48-bit Virtual Address (x86-64, 4 KiB pages)\n"
            "+--------+--------+--------+--------+------------+\n"
            "| PML4:9 | PDPT:9 |  PD:9  |  PT:9  | Offset:12  |\n"
            "+---+----+---+----+---+----+---+----+-----+------+\n"
            "    |        |        |        |          |\n"
            "  CR3 ---> [PML4] -> [PDPT] -> [PD] -> [PT] -> PFN\n"
            "                                                |\n"
            "Fast path (99%+):  VPN --(TLB Hit)--> PFN ------+---> Physical Addr [PFN | Offset]\n"
            "Slow path (<1%):   TLB Miss -> 4-level walk -> fill TLB -> retry load"
        ),
        worked_example=(
            "Suppose a system has 32-bit virtual addresses, 4 KiB pages (12-bit offset), and 4-byte PTEs.\n"
            "1. Virtual Page Number (VPN) = 32 - 12 = 20 bits → 2^20 = 1,048,576 possible pages.\n"
            "2. A flat page table needs 2^20 × 4 B = 4 MiB per process—even for a tiny 16 KiB `ls` process!\n"
            "3. Split into 2 levels: 10-bit Page Directory Index + 10-bit Page Table Index + 12-bit Offset.\n"
            "   Each page table holds 2^10 = 1024 entries × 4 B = 4 KiB (one page).\n"
            "4. If the process uses only 1 code page (bottom) and 1 stack page (top), we allocate:\n"
            "   1 Page Directory (4 KiB) + 2 Leaf Page Tables (8 KiB) = 12 KiB total (341× smaller!).\n"
            "5. Effective Access Time (EAT) with 98% TLB hit rate, 1 ns TLB, 60 ns RAM:\n"
            "   EAT = 0.98 × (1 + 60) + 0.02 × (1 + 2×60 + 60) = 59.78 + 3.62 = 63.4 ns."
        ),
        python_code=(
            "def translate_2level(va: int, page_dir: dict[int, dict[int, int]], tlb: dict[int, int]) -> tuple[int, str]:\n"
            "    \"\"\"Simulate 32-bit 2-level paging (10-10-12) with a software TLB.\"\"\"\n"
            "    vpn = va >> 12\n"
            "    offset = va & 0xFFF\n"
            "    if vpn in tlb:\n"
            "        return (tlb[vpn] << 12) | offset, 'TLB_HIT'\n"
            "    pd_idx = (va >> 22) & 0x3FF\n"
            "    pt_idx = (va >> 12) & 0x3FF\n"
            "    pt = page_dir.get(pd_idx)\n"
            "    if pt is None or pt_idx not in pt:\n"
            "        raise MemoryError(f'Page fault at VA 0x{va:08x}')\n"
            "    pfn = pt[pt_idx]\n"
            "    tlb[vpn] = pfn\n"
            "    return (pfn << 12) | offset, 'TLB_MISS_WALK'"
        ),
        common_pitfalls=[
            "Confusing a TLB miss with a Page Fault: a TLB miss only means the translation wasn't cached in the TLB (page is still in RAM). A Page Fault means the PTE Present bit is 0 (disk swap, copy-on-write, or invalid segfault).",
            "Forgetting that multi-level page tables trade time for space: deeper radix trees save RAM on sparse address spaces but increase TLB miss penalty (4 memory accesses on x86-64, up to 24 under nested VM 2D page walks!).",
            "Row-major vs. column-major stride traps: striding by 4096 bytes across a large matrix triggers a TLB miss on EVERY access once active pages exceed TLB capacity.",
        ],
        active_recall=[
            QA(
                question="Why is a 4-level x86-64 page table organized as 9-9-9-9-12 bits instead of 10-10-10-6-12?",
                answer="Each PTE is 8 bytes on x86-64, and a page is 4096 bytes. 4096 / 8 = 512 = 2^9 entries, so 9 bits per level makes every page-table node fit cleanly inside exactly one 4 KiB physical page frame.",
                hint="Divide 4096 bytes by 8-byte PTE size.",
            ),
            QA(
                question="How does Copy-on-Write (CoW) `fork()` use PTE protection bits?",
                answer="The OS shares the parent's physical pages with the child and clears the Write (R/W) bit in both page tables. Reads proceed at full speed; the first write triggers a protection page fault, and the kernel allocates a private copy, updates the PTE to writable, and restarts the faulting instruction.",
                hint="Think about what happens to the R/W bit right after fork().",
            ),
            QA(
                question="Why can two processes with identical virtual address 0x7fff1000 safely share a PCID-tagged TLB without flushing?",
                answer="Each TLB entry stores (PCID, VPN) → PFN. A lookup succeeds only if both the VPN and the CPU's current CR3 PCID match, preventing cross-process translation aliasing.",
            ),
        ],
        practice_problems=[
            "Calculate the maximum virtual memory addressable by 4-level vs. 5-level (LA57) x86-64 paging.",
            "Benchmark row-major vs. 4 KiB-strided sum in C++ with `perf stat -e dTLB-load-misses`.",
            "Trace how `mmap` demand-zeroing avoids allocating physical frames until first touch.",
        ],
        tags=["os", "ostep", "virtual-memory", "paging", "tlb", "systems"],
    ),
    StudyUnit(
        id="book-ostep-cpu-scheduling-mlfq",
        track="Systems & OS",
        kind="book_chapter",
        title="CPU Scheduling: MLFQ, Proportional Share & Starvation Prevention",
        source_book="OSTEP — Operating Systems: Three Easy Pieces (Ch. 7–9)",
        estimated_minutes=19,
        intuition=(
            "A CPU scheduler faces a paradox: to minimize average turnaround time (SJF/STCF), you "
            "need to know each job's future runtime, yet the OS cannot predict the future. "
            "Multi-Level Feedback Queue (MLFQ) solves this by treating past behavior as a proxy for "
            "the future: interactive/I/O-bound jobs naturally relinquish the CPU before their slice "
            "expires and stay at high priority (snappy response time), while CPU-bound hogs burn "
            "their allotment and sink to lower queues with larger time quanta."
        ),
        core_concepts=[
            "Metrics Tension: Turnaround Time (T_completion - T_arrival) favors SJF/STCF (batch throughput), whereas Response Time (T_first_run - T_arrival) favors Round Robin (interactive UX). Increasing RR quantum improves context-switch amortization but worsens response latency.",
            "The 5 Rules of MLFQ: (1) Higher priority runs first; (2) Equal priority runs Round Robin; (3) New jobs enter top queue; (4) Once a job exhausts its total time allotment at a level (regardless of how many times it yielded!), demote it one level; (5) Periodically boost ALL jobs back to the top queue every period S.",
            "Anti-Gaming Fix (Rule 4 Accounting): Naive MLFQ reset priority whenever a job issued I/O before its slice ended—allowing a malicious process to do 99% CPU + 1% dummy I/O and monopolize the CPU. Tracking cumulative allotment per level closes this exploit.",
            "Priority Boost (Rule 5): Fixes both starvation (long CPU jobs never running when interactive tasks flood the system) and phase changes (a batch job turning interactive).",
            "Proportional Share & Linux CFS/EEVDF: Instead of rigid queues, Lottery/Stride scheduling allocates shares proportionally. Linux CFS tracks `vruntime` (virtual runtime scaled inversely by nice weight) in a Red-Black Tree and always runs the leftmost (smallest `vruntime`) task; Linux 6.6+ moved to EEVDF to bound latency slices cleanly.",
        ],
        ascii_diagram=(
            "MLFQ Priority Queues (Demotion on allotment expiry; Boost every S ms)\n"
            "  Q2 (High, q=10ms) : [Shell] -> [Browser UI]   <-- New jobs enter here\n"
            "         | (allotment exhausted)\n"
            "         v\n"
            "  Q1 (Med,  q=20ms) : [Compiler Pass]\n"
            "         | (allotment exhausted)\n"
            "         v\n"
            "  Q0 (Low,  q=40ms) : [PyTorch DataLoader] -> [Video Encode]\n"
            "         ^____________________________________________|\n"
            "                  Periodic Priority Boost (S)"
        ),
        worked_example=(
            "Compare Turnaround & Response for Jobs A (100ms CPU), B (10ms CPU), C (10ms CPU) arriving at t=0:\n"
            "• FIFO (A, B, C): A finishes 100, B finishes 110, C finishes 120.\n"
            "  Avg Turnaround = (100+110+120)/3 = 110ms (Convoy Effect!). Avg Response = (0+100+110)/3 = 70ms.\n"
            "• SJF (B, C, A): B finishes 10, C finishes 20, A finishes 120.\n"
            "  Avg Turnaround = (10+20+120)/3 = 50ms (optimal!). Avg Response = (0+10+20)/3 = 10ms.\n"
            "• RR (quantum = 5ms): B finishes at 25, C finishes at 30, A finishes at 120.\n"
            "  Avg Response = (0+5+10)/3 = 5ms (best UX), Avg Turnaround = (25+30+120)/3 = 58.3ms."
        ),
        python_code=(
            "import heapq\n\n"
            "def cfs_pick_next(runqueue: list[tuple[float, int, int]], slice_ms: float = 4.0) -> tuple[int, float]:\n"
            "    \"\"\"Minimal CFS vruntime step: heap items are (vruntime, pid, weight).\"\"\"\n"
            "    vruntime, pid, weight = heapq.heappop(runqueue)\n"
            "    nice_0_weight = 1024.0\n"
            "    vruntime += slice_ms * (nice_0_weight / weight)\n"
            "    heapq.heappush(runqueue, (vruntime, pid, weight))\n"
            "    return pid, vruntime"
        ),
        common_pitfalls=[
            "Setting RR quantum too small: if quantum = 1ms and context switch + cache cold-start costs 0.2ms, you throw away 20% of total CPU capacity on overhead.",
            "Forgetting Priority Inversion: a low-priority task holding a mutex needed by a high-priority task gets preempted by a medium-priority task. Fix: Priority Inheritance Protocol (temporary boost of lock holder).",
            "Assuming CFS uses `O(1)` lookup: Linux CFS uses a Red-Black Tree (`O(log N)` insert/delete, `O(1)` cached leftmost pointer `rb_leftmost`).",
        ],
        active_recall=[
            QA(
                question="How does MLFQ prevent a CPU-bound job from gaming the scheduler with frequent tiny I/O calls?",
                answer="By accounting for the job's cumulative CPU time spent at a priority level rather than resetting its timer on every voluntary yield. Once the cumulative allotment is used up, the job is demoted.",
            ),
            QA(
                question="In Linux CFS, what happens to a process's `vruntime` when it wakes up after sleeping for 10 seconds?",
                answer="CFS sets its `vruntime` to at least `min_vruntime` (minus a small sleeper bonus) so it cannot starve other processes by hoarding 10 seconds of virtual runtime credit.",
            ),
            QA(
                question="What is the Convoy Effect in CPU scheduling?",
                answer="When several short interactive or I/O-bound jobs queue behind a single long-running CPU-bound job in a non-preemptive FIFO scheduler, drastically inflating average turnaround and response times.",
            ),
        ],
        practice_problems=[
            "LeetCode 621 — Task Scheduler (cooldown scheduling with max-heap / greedy idle slots).",
            "LeetCode 1834 — Single-Threaded CPU (SJF simulation with arrival-time sorting + min-heap).",
            "Inspect live CFS weights and `vruntime` on Arch Linux via `/proc/<pid>/sched`.",
        ],
        tags=["os", "ostep", "scheduling", "mlfq", "cfs", "linux"],
    ),
    StudyUnit(
        id="book-ddia-lsm-vs-btrees",
        track="Data Systems",
        kind="book_chapter",
        title="Storage Engines: LSM-Trees & SSTables vs. B-Trees",
        source_book="DDIA — Designing Data-Intensive Applications (Ch. 3)",
        estimated_minutes=20,
        intuition=(
            "Every database storage engine faces a fundamental physical trade-off between write "
            "throughput and read latency. B-Trees (Postgres, MySQL InnoDB) update fixed 4–16 KiB "
            "pages in place—giving predictable O(log_B N) reads and clean row-level locking at the "
            "cost of random disk writes and write amplification. LSM-Trees (RocksDB, Cassandra, "
            "LevelDB) turn random writes into sequential append-only logs plus sorted immutable "
            "files (SSTables) merged in the background—achieving massive write throughput and tight "
            "compression, at the cost of checking multiple levels on reads and background compaction spikes."
        ),
        core_concepts=[
            "LSM Write Path: (1) Append to disk Write-Ahead Log (WAL) for crash durability; (2) Insert into in-memory balanced tree (MemTable, e.g., SkipList or Red-Black Tree); (3) When MemTable exceeds threshold (e.g., 64 MiB), flush sequentially to disk as an immutable Sorted String Table (SSTable).",
            "LSM Read Path & Bloom Filters: Check MemTable → L0 SSTables (overlapping key ranges!) → L1..Lk (non-overlapping). For missing keys, querying every level would be disastrous—per-SSTable Bloom filters reject ~99% of absent-key disk reads in RAM with zero false negatives.",
            "Compaction Strategies: Size-Tiered Compaction (STCS, Cassandra) optimizes write amplification but needs up to 2× temporary disk space. Leveled Compaction (LCS, RocksDB) limits space amplification (~1.1×) and read amplification at the cost of higher write amplification.",
            "B-Tree Crash Recovery & Page Splits: Modifying a full 8 KiB B-Tree leaf triggers a page split plus parent pointer updates—a crash mid-split would corrupt the tree. B-Trees therefore also maintain a WAL (redo log) and use latches (lightweight locks) for concurrent tree traversal.",
            "Write Amplification Comparison: B-Trees rewrite an entire 8 KiB page even for a 10-byte update (+ WAL + doublewrite buffer in InnoDB). LSM-Trees write sequentially in batches, achieving higher write throughput and ~2–4× better compression (no internal page fragmentation).",
        ],
        ascii_diagram=(
            "LSM-Tree Write & Read Flow (RocksDB / LevelDB)\n"
            "  Write(k,v) ──┬──> [WAL (append-only disk)]\n"
            "               └──> [MemTable (RAM SkipList)]\n"
            "                         │ flush when > 64 MiB\n"
            "                         v\n"
            "  L0 SSTables (overlapping): [SST_3] [SST_2] [SST_1]  <-- Bloom Filter per SST\n"
            "                         │ background merge-sort compaction\n"
            "                         v\n"
            "  L1 SSTables (disjoint)   : [a..f]  [g..m]  [n..z]\n"
            "                         │\n"
            "  L2 SSTables (10× larger) : [a..c][d..f][g..i][j..m]..."
        ),
        worked_example=(
            "Why does a 4-level B-Tree with 4 KiB pages and branching factor 500 hold ~256 TiB?\n"
            "• Level 0 (root): 1 page = 500 child pointers\n"
            "• Level 1: 500 pages = 250,000 pointers\n"
            "• Level 2: 250,000 pages = 125,000,000 pointers\n"
            "• Level 3 (leaves): 125M × 4 KiB ≈ 500 GiB (and with 16 KiB pages + 1000 fanout → >100 TiB!).\n"
            "• Even better: levels 0–2 sit comfortably in RAM buffer pool, so a point lookup costs ONLY 1 disk I/O.\n"
            "• Meanwhile, deleting a key in an LSM-Tree does NOT erase it immediately—it writes a special\n"
            "  'tombstone' record; the old value is physically reclaimed only when compaction merges both layers."
        ),
        python_code=(
            "import bisect\n\n"
            "class MiniLSM:\n"
            "    \"\"\"Toy LSM-Tree: MemTable + immutable sorted SSTables with tombstone deletes.\"\"\"\n"
            "    TOMBSTONE = object()\n\n"
            "    def __init__(self, flush_limit: int = 4) -> None:\n"
            "        self.memtable: dict[str, object] = {}\n"
            "        self.sstables: list[list[tuple[str, object]]] = []  # newest first\n"
            "        self.flush_limit = flush_limit\n\n"
            "    def put(self, key: str, value: str) -> None:\n"
            "        self.memtable[key] = value\n"
            "        if len(self.memtable) >= self.flush_limit:\n"
            "            self.sstables.insert(0, sorted(self.memtable.items()))\n"
            "            self.memtable.clear()\n\n"
            "    def delete(self, key: str) -> None:\n"
            "        self.memtable[key] = self.TOMBSTONE\n\n"
            "    def get(self, key: str) -> str | None:\n"
            "        if key in self.memtable:\n"
            "            v = self.memtable[key]\n"
            "            return None if v is self.TOMBSTONE else str(v)\n"
            "        for sst in self.sstables:\n"
            "            i = bisect.bisect_left(sst, (key, ''))\n"
            "            if i < len(sst) and sst[i][0] == key:\n"
            "                v = sst[i][1]\n"
            "                return None if v is self.TOMBSTONE else str(v)\n"
            "        return None"
        ),
        common_pitfalls=[
            "Forgetting that LSM-Trees still have a worst-case p99 tail-latency problem: heavy compaction saturates SSD I/O bandwidth and stalls foreground queries if rate-limiting isn't tuned.",
            "Ignoring Bloom filter false positives: a Bloom filter NEVER says 'absent' when a key exists (0% false negatives), so you only skip an SSTable on a negative answer; a positive still checks the SSTable.",
            "Thinking B-Trees don't use a WAL: B-Trees MUST write to a WAL before mutating pages in-place so partial page splits can be replayed cleanly after power loss.",
        ],
        active_recall=[
            QA(
                question="Why can B-Trees implement strict row-level locks / unique constraints more naturally than LSM-Trees?",
                answer="In a B-Tree, every key exists in exactly one place in the index, so attaching a lock or checking uniqueness inspects a single leaf page. In an LSM-Tree, multiple versions of a key can coexist across MemTable and SSTable levels until compaction.",
            ),
            QA(
                question="How are deletes handled in an LSM-Tree, and why can delete-heavy workloads slow down range scans?",
                answer="Deletes append a tombstone marker. Before compaction discards tombstones, range scans must skip over thousands of tombstones ('tombstone accumulation'), inflating read latency.",
            ),
            QA(
                question="What exact problem do per-SSTable Bloom filters solve?",
                answer="They prevent unnecessary disk reads on point lookups for keys that do not exist in the database (or only exist in deeper levels) by quickly ruling out SSTables in memory.",
            ),
        ],
        practice_problems=[
            "Design an SSTable sparse index (1 offset per 4 KiB block) and calculate RAM overhead for 100M keys.",
            "Compare PostgreSQL B-Tree vs. RocksDB LSM write amplification for 100-byte random updates.",
            "LeetCode 23 — Merge k Sorted Lists (exact algorithm inside LSM SSTable k-way merge compaction!).",
        ],
        tags=["databases", "ddia", "lsm-tree", "b-tree", "storage-engines"],
    ),
    StudyUnit(
        id="book-sutton-barto-td-qlearning",
        track="AI & Reinforcement Learning",
        kind="book_chapter",
        title="Temporal-Difference Learning, Q-Learning & Function Approximation",
        source_book="Sutton & Barto — Reinforcement Learning: An Introduction (Ch. 6 & 9–11)",
        estimated_minutes=20,
        intuition=(
            "Monte Carlo methods wait until an episode ends to know the true return G_t—impossible "
            "in continuing tasks and excruciatingly high-variance in long games like Pac-Man. Dynamic "
            "Programming bootstraps immediately from next-state estimates but requires a complete "
            "transition model P(s'|s,a). Temporal-Difference (TD) learning fuses the best of both: "
            "it learns directly from raw experience (model-free like MC) AND updates guesses from "
            "other guesses on every single step (bootstrapping like DP). When states explode into "
            "millions of Pac-Man board configurations, linear/neural function approximation replaces "
            "the lookup table—unlocking generalization, while introducing the notorious Deadly Triad."
        ),
        core_concepts=[
            "TD(0) Update & TD Error: V(S_t) ← V(S_t) + α [R_{t+1} + γ V(S_{t+1}) - V(S_t)]. The bracketed term δ_t is the TD error—the surprise between what you predicted and what happened one step later plus your new outlook.",
            "SARSA (On-Policy) vs. Q-Learning (Off-Policy): SARSA updates toward Q(S_{t+1}, A_{t+1}) using the ACTUAL exploratory action taken (safer near cliffs/ghosts under ε-greedy). Q-Learning updates toward max_a Q(S_{t+1}, a), directly learning the optimal policy q* regardless of exploration—but suffers from maximization bias (fixed by Double Q-Learning).",
            "Connecting Directly to RL Pac-Man: Raw grid states have O(2^{pellets} × W^2 × H^2) states—tabular Q-learning never revisits the same state twice! Approximate Q-Learning writes Q(s,a; w) = w · f(s,a) with hand-crafted features (BFS distance to nearest food, distance to active ghost, whether ghost is scared, # ghosts 1-step away). Gradient update: w ← w + α δ_t f(s,a).",
            "The Deadly Triad (Ch. 11.3): Combining (1) Function Approximation, (2) Bootstrapping (TD/Q-learning), and (3) Off-Policy learning can diverge unboundedly! DQN stabilizes this via Experience Replay (breaks temporal correlation) and a frozen Target Network (stabilizes moving TD target y_t = r + γ max_{a'} Q(s', a'; θ^-)).",
            "Exploration vs. Exploitation: Decaying ε-greedy ensures asymptotic GLIE (Greedy in the Limit with Infinite Exploration); Optimistic Initial Values encourage early coverage in tabular domains.",
        ],
        ascii_diagram=(
            "TD Learning Backup & Pac-Man Approximate Q-Learning Loop\n"
            "  State s_t ──(ε-greedy a_t)──> Env (Pac-Man) ──> Reward r_{t+1}, Next s_{t+1}\n"
            "                                                         │\n"
            "  TD Target y_t = r_{t+1} + γ · max_{a'} Q_w(s_{t+1}, a')\n"
            "  TD Error  δ_t = y_t - Q_w(s_t, a_t)\n"
            "  Weight Update:  w  <--  w + α · δ_t · ∇_w Q_w(s_t, a_t)\n"
            "                                         └─ for linear Pac-Man: features f(s_t, a_t)\n"
            "\n"
            "  Cliff/Ghost Warning:\n"
            "    SARSA      -> learns SAFE path (accounts for ε random steps into ghosts)\n"
            "    Q-Learning -> learns OPTIMAL tight path (assumes greedy play at test time)"
        ),
        worked_example=(
            "Approximate Q-Learning Step in Pac-Man (γ = 0.9, α = 0.1):\n"
            "Features f(s, a) = [inv_dist_food, ghost_1_step_away, eats_food]:\n"
            "Current weights w = [2.0, -5.0, 1.5].\n"
            "1. In state s, action East has f(s, East) = [0.5, 0.0, 1.0] → Q(s, East) = 2.0(0.5) + 0 + 1.5(1.0) = 2.5.\n"
            "2. Pac-Man moves East, eats a pellet (r = +10), and lands in s' where max_{a'} Q(s', a') = 3.0.\n"
            "3. TD Target y = 10 + 0.9 × 3.0 = 12.7.   TD Error δ = 12.7 - 2.5 = +10.2.\n"
            "4. Semi-gradient update w ← w + 0.1 × 10.2 × [0.5, 0.0, 1.0] = [2.51, -5.0, 2.52].\n"
            "Notice how eating a pellet reinforces BOTH `inv_dist_food` and `eats_food` across ALL unseen maps!"
        ),
        python_code=(
            "def approx_q_update(\n"
            "    weights: dict[str, float],\n"
            "    features: dict[str, float],\n"
            "    reward: float,\n"
            "    next_max_q: float,\n"
            "    done: bool,\n"
            "    alpha: float = 0.05,\n"
            "    gamma: float = 0.95,\n"
            ") -> float:\n"
            "    \"\"\"Semi-gradient linear Q-learning update (ideal for feature-based Pac-Man).\"\"\"\n"
            "    q_sa = sum(weights.get(k, 0.0) * v for k, v in features.items())\n"
            "    target = reward if done else reward + gamma * next_max_q\n"
            "    td_error = target - q_sa\n"
            "    for k, val in features.items():\n"
            "        weights[k] = weights.get(k, 0.0) + alpha * td_error * val\n"
            "    return td_error"
        ),
        common_pitfalls=[
            "Forgetting the `done` terminal mask: at a terminal state (e.g., Pac-Man caught by ghost, r=-500), target MUST be `reward` alone, NOT `reward + gamma * max Q(s')`!",
            "Unnormalized features in linear Q-learning: if `dist_to_food` ranges up to 50 while `eats_food` is 0/1, gradients explode (`w` diverges to ±inf). Always scale features to [0, 1] (e.g. `bfs_dist / (W * H)`).",
            "Confusing Q-Learning maximization bias: taking `max_a Q` over noisy estimates yields positive bias (`E[max(X_i)] >= max(E[X_i])`). Double Q-Learning decouples action selection (`argmax Q_1`) from evaluation (`Q_2`).",
        ],
        active_recall=[
            QA(
                question="What are the three elements of Sutton & Barto's Deadly Triad, and how does DQN mitigate them?",
                answer="Function approximation + Bootstrapping + Off-policy learning. DQN stabilizes training with an Experience Replay buffer (de-correlating consecutive transitions) and a periodically synced Target Network (stopping the TD target from chasing its own tail).",
            ),
            QA(
                question="Why does SARSA outperform Q-Learning *during training* on Cliff Walking with ε=0.1?",
                answer="SARSA is on-policy: it accounts for the ε probability of randomly stepping off the cliff and learns a conservative path away from the edge. Q-Learning hugs the cliff (optimal greedy path), so ε-exploration repeatedly knocks it off during training.",
            ),
            QA(
                question="Why is linear TD(0) called a 'semi-gradient' method rather than true stochastic gradient descent?",
                answer="Because the TD target R + γ V(S'; w) also depends on w, yet we differentiate only through the prediction V(S; w) and treat the target as a fixed constant.",
            ),
        ],
        practice_problems=[
            "Implement Double Q-Learning in a 2-state maximization-bias bandit MDP and plot % left-action.",
            "Add BFS-based scared-ghost vs. active-ghost features to your RL Pac-Man agent and compare win rate over 500 episodes.",
            "Derive the exact Bellman Optimality Equation for q*(s, a).",
        ],
        tags=["rl", "sutton-barto", "q-learning", "td-learning", "pacman", "ai-ml"],
    ),
    StudyUnit(
        id="book-llm-scratch-attention-kvcache",
        track="AI & Deep Learning",
        kind="book_chapter",
        title="Scaled Dot-Product Self-Attention, Causal Masking & KV-Cache Math",
        source_book="Build an LLM from Scratch — Sebastian Raschka (Ch. 3 & 4)",
        estimated_minutes=20,
        intuition=(
            "A token embedding like 'bank' is static until surrounding context disambiguates "
            "'river bank' vs. 'bank account'. Self-attention lets every token dynamically query "
            "every prior token to build a context-aware weighted average of their Values. Scaling "
            "dot products by 1/√d_k prevents softmax saturation as dimension grows; causal masking "
            "blocks peeking at future tokens during autoregressive training; and KV-caching avoids "
            "recomputing O(T²) projections at inference time, turning generation from O(T³) into O(T²)—at "
            "the price of GPU VRAM bandwidth."
        ),
        core_concepts=[
            "Attention Formula: Attention(Q, K, V) = softmax((Q K^T) / √d_k + M) V, where Q, K, V ∈ R^{T × d_k}. Without 1/√d_k, if q_i, k_j ~ N(0, 1), then Var(q·k) = d_k, pushing softmax inputs to extremes where gradients vanish toward 0.",
            "Causal Masking Mechanics: Add a strictly upper-triangular matrix M with -∞ above the main diagonal BEFORE softmax (never multiply by 0 after softmax without renormalizing, or probability mass leaks!).",
            "Multi-Head Attention (MHA) Tensor Shapes: Input X ∈ [B, T, d_model] projects into Q, K, V ∈ [B, T, d_model], reshaped to [B, H, T, d_k] where d_model = H × d_k. Each head learns distinct subspaces (syntax, coreference, induction heads) in parallel, then concatenates back and multiplies by W_O.",
            "KV-Cache Inference Math: When generating token t+1, only q_{t+1} is new; all prior k_1..t and v_1..t are unchanged! Cache size per token across L layers (fp16 = 2 bytes) is: 2 (K & V) × L × H_kv × d_k × 2 bytes. For Llama-3-8B (L=32, GQA H_kv=8, d_k=128): 2 × 32 × 8 × 128 × 2 = 131 KiB/token (~1 GiB at 8k context).",
            "Why Grouped-Query Attention (GQA) Exists: Decoding is memory-bandwidth bound (loading KV-cache from HBM for every single output token). Sharing K/V heads across groups of Q heads shrinks KV-cache memory and bandwidth 4–8× with negligible perplexity loss.",
        ],
        ascii_diagram=(
            "Causal Multi-Head Attention + KV-Cache (Decode Step t)\n"
            "  New token x_t [B, 1, d] ─┬─> W_Q ─> q_t [B, H, 1, d_k]\n"
            "                           ├─> W_K ─> k_t ──> concat ─> K_cache [B, H, t, d_k]\n"
            "                           └─> W_V ─> v_t ──> concat ─> V_cache [B, H, t, d_k]\n"
            "\n"
            "  Scores = (q_t @ K_cache^T) / sqrt(d_k)   shape: [B, H, 1, t]\n"
            "  Out    = softmax(Scores) @ V_cache       shape: [B, H, 1, d_k] -> W_O"
        ),
        worked_example=(
            "Variance Scaling Proof (Why 1/√d_k?):\n"
            "Let q, k ∈ R^{d_k} have i.i.d. components with mean 0 and variance 1.\n"
            "• E[q · k] = Σ_{i=1}^{d_k} E[q_i] E[k_i] = 0.\n"
            "• Var(q · k) = Σ_{i=1}^{d_k} Var(q_i k_i) = Σ (E[q_i^2] E[k_i^2]) = d_k.\n"
            "• For d_k = 64, std(q · k) = 8! Softmax([16, -8, 2]) ≈ [0.999999, 0, 0] → Jacobian diag(p) - pp^T ≈ 0.\n"
            "• Dividing by √d_k = 8 restores Var((q · k) / √d_k) = d_k / d_k = 1, keeping softmax smooth and gradients healthy.\n\n"
            "KV-Cache VRAM Calculation (GPT-style: L=32, d_model=4096, fp16, MHA, T=4096, B=1):\n"
            "Bytes = 2 (K,V) × 32 layers × 4096 dim × 4096 tokens × 2 bytes = 2,147,483,648 B = 2.0 GiB per request!"
        ),
        python_code=(
            "import math\n\n"
            "def causal_self_attention(q: list[list[float]], k: list[list[float]], v: list[list[float]]) -> list[list[float]]:\n"
            "    \"\"\"Pure-Python scaled dot-product causal self-attention for T x d_k matrices.\"\"\"\n"
            "    t_len = len(q)\n"
            "    d_k = len(q[0])\n"
            "    scale = 1.0 / math.sqrt(d_k)\n"
            "    out: list[list[float]] = []\n"
            "    for i in range(t_len):\n"
            "        # Only attend to j <= i (causal mask)\n"
            "        logits = [sum(q[i][d] * k[j][d] for d in range(d_k)) * scale for j in range(i + 1)]\n"
            "        m = max(logits)\n"
            "        exps = [math.exp(x - m) for x in logits]\n"
            "        denom = sum(exps)\n"
            "        weights = [e / denom for e in exps]\n"
            "        row = [sum(weights[j] * v[j][d] for j in range(i + 1)) for d in range(len(v[0]))]\n"
            "        out.append(row)\n"
            "    return out"
        ),
        common_pitfalls=[
            "Applying the causal mask AFTER softmax instead of setting future logits to -inf BEFORE softmax (breaks probability normalization unless you re-divide).",
            "Forgetting positional encoding (RoPE / sinusoidal): pure self-attention is permutation-equivariant—without position info, 'dog bites man' and 'man bites dog' produce identical attention weights.",
            "Confusing Prefill vs. Decode bottlenecks: Prefill (processing the prompt) is compute-bound (large matrix-matrix GEMMs); Decode (1 token/step with KV-cache) is memory-bandwidth bound (GEMV).",
        ],
        active_recall=[
            QA(
                question="Prove why dot products in self-attention are scaled by 1/√d_k.",
                answer="If q and k have zero-mean unit-variance entries, q·k has variance d_k. Dividing by √d_k normalizes the variance back to 1 so softmax does not saturate into near-one-hot distributions with vanishing gradients.",
            ),
            QA(
                question="Why is LLM autoregressive decoding memory-bandwidth bound rather than compute-bound?",
                answer="Generating 1 token computes tiny vector-matrix products (low FLOPs) while having to stream ALL model weights AND the entire KV-cache from GPU HBM for every single token, yielding low arithmetic intensity.",
            ),
            QA(
                question="How does Grouped-Query Attention (GQA) shrink the KV-cache without hurting quality much?",
                answer="Multiple Query heads share a single Key and Value head (e.g., 32 Q heads share 8 KV heads → 4× smaller KV-cache), cutting VRAM usage and decode bandwidth proportionally.",
            ),
        ],
        practice_problems=[
            "Implement Multi-Head Causal Attention with KV-cache in PyTorch and verify output matches non-cached decode to 1e-5.",
            "Compute the KV-cache memory for Qwen2.5-Coder-7B (28 layers, 4 KV heads, d_k=128, fp16) at 32k context.",
            "Explain FlashAttention's online-softmax tiling trick that cuts attention HBM reads from O(T²) to O(T).",
        ],
        tags=["llm", "transformers", "attention", "kv-cache", "deep-learning"],
    ),
    StudyUnit(
        id="book-crafting-interpreters-vm-gc",
        track="Compilers & Languages",
        kind="book_chapter",
        title="Pratt Parsing, Bytecode VMs & Mark-Sweep Garbage Collection",
        source_book="Crafting Interpreters — Robert Nystrom (Ch. 17, 24 & 26)",
        estimated_minutes=19,
        intuition=(
            "Tree-walk interpreters are easy to write, yet every expression evaluation chases "
            "scattered heap pointers and wrecks CPU caches. A single-pass bytecode compiler using "
            "Pratt (Top-Down Operator Precedence) parsing translates source directly into dense, "
            "cache-friendly stack-VM instructions without even allocating an AST. To manage heap "
            "objects safely without reference-counting cycles, a tri-color Mark-Sweep Garbage "
            "Collector traces reachability from stack/global roots and sweeps unreachable memory."
        ),
        core_concepts=[
            "Pratt Parsing Elegance: Instead of writing 12 nested recursive-descent functions for precedence levels, a lookup table maps each TokenType to (prefix_fn, infix_fn, precedence). `parsePrecedence(min_prec)` parses a prefix expression, then loops while `min_prec <= next_token.precedence`, invoking `infix_fn`. Right-associativity (like `=` or `^`) simply recurses with `prec` instead of `prec + 1`.",
            "Stack-Based Bytecode VM: Instructions like `OP_CONSTANT 0`, `OP_ADD`, `OP_JUMP_IF_FALSE` live in a contiguous `uint8_t[]` array. Operands sit on a contiguous value stack (L1-cache resident!). Dispatch loop switches on opcode (or uses GCC computed-goto threaded dispatch for ~25% speedup).",
            "CallFrames & Upvalues (Closures): Each function call pushes a CallFrame pointing to its IP and base slot on the shared value stack. Captured local variables ('upvalues') point into the stack while open, and 'close' onto the heap when the enclosing frame returns.",
            "Tri-Color Mark-Sweep GC: Every object is White (unvisited), Gray (reachable, children not yet scanned), or Black (reachable, children scanned). Start by marking Roots (value stack, call frames, globals, open upvalues) Gray → pop Gray, mark its references Gray, color it Black → Sweep all remaining White objects and reset Black→White.",
            "Self-Adjusting GC Threshold: Trigger GC when `bytesAllocated > nextGC`, then update `nextGC = bytesAllocated * GC_HEAP_GROW_FACTOR` (typically 2). This amortizes GC cost to O(1) per allocated byte while adapting naturally to live heap size.",
        ],
        ascii_diagram=(
            "Pratt Parser + Stack VM + Tri-Color GC\n"
            "  Source: \"1 + 2 * 3\"\n"
            "     │ Pratt parsePrecedence() (prefix/infix table)\n"
            "     v\n"
            "  Bytecode: [CONST 1][CONST 2][CONST 3][MUL][ADD]\n"
            "  VM Stack: [1] -> [1, 2] -> [1, 2, 3] -> [1, 6] -> [7]\n"
            "\n"
            "  Tri-Color Invariant (Never Black -> White directly):\n"
            "    Roots ──> [Black: scanned] ──> [Gray: worklist] ──> [White: unvisited -> SWEEP]"
        ),
        worked_example=(
            "Trace Pratt `parsePrecedence(PREC_ASSIGNMENT)` on `1 + 2 * 3`:\n"
            "1. Prefix for `1` emits `CONST 1`.\n"
            "2. Next token is `+` (prec=TERM >= ASSIGNMENT): call `binary(+)`.\n"
            "3. `binary(+)` calls `parsePrecedence(TERM + 1 = FACTOR)`:\n"
            "   a. Prefix for `2` emits `CONST 2`.\n"
            "   b. Next token is `*` (prec=FACTOR >= FACTOR): call `binary(*)`.\n"
            "   c. `binary(*)` calls `parsePrecedence(FACTOR + 1 = UNARY)` → emits `CONST 3`.\n"
            "   d. `binary(*)` emits `OP_MUL`.\n"
            "4. `binary(+)` emits `OP_ADD`.\n"
            "Resulting bytecode executes `2*3` before `+1` with zero AST nodes allocated!"
        ),
        python_code=(
            "def eval_stack_vm(bytecode: list[tuple[str, int | None]]) -> int:\n"
            "    \"\"\"Minimal stack-based bytecode interpreter.\"\"\"\n"
            "    stack: list[int] = []\n"
            "    for op, arg in bytecode:\n"
            "        if op == 'CONST' and arg is not None:\n"
            "            stack.append(arg)\n"
            "        elif op == 'ADD':\n"
            "            b, a = stack.pop(), stack.pop()\n"
            "            stack.append(a + b)\n"
            "        elif op == 'MUL':\n"
            "            b, a = stack.pop(), stack.pop()\n"
            "            stack.append(a * b)\n"
            "        elif op == 'NEG':\n"
            "            stack.append(-stack.pop())\n"
            "    return stack[-1]"
        ),
        common_pitfalls=[
            "GC bugs during allocation: creating a temporary object (like string concatenation) BEFORE pushing it onto the VM stack can let a triggered GC free it mid-operation! Always push roots or disable GC during construction.",
            "Confusing reachability with liveness: GC frees *unreachable* objects, not merely unused ones—forgetting to clear stale references in a global cache still leaks memory ('loitering').",
            "Left- vs. Right-associativity off-by-one in Pratt parsing: left-associative ops recurse with `prec + 1`; right-associative ops recurse with `prec`.",
        ],
        active_recall=[
            QA(
                question="Why can't pure Reference Counting alone reclaim cyclic data structures, whereas Mark-Sweep GC can?",
                answer="In a cycle A ↔ B, both objects maintain refcount ≥ 1 even when no root points to them, so refcount never hits zero. Mark-Sweep traces reachability from roots—unreachable cycles stay White and are swept.",
            ),
            QA(
                question="How does a Pratt parser handle right-associative operators like `a = b = c`?",
                answer="Its infix parselet recurses with `parsePrecedence(PREC_ASSIGNMENT)` (same precedence) instead of `PREC_ASSIGNMENT + 1`, allowing the right-hand side to absorb another `=`.",
            ),
            QA(
                question="Why are closed-over local variables ('upvalues') moved to the heap only when their stack frame exits?",
                answer="Keeping them on the stack while the frame is alive avoids heap allocation in the common case and keeps mutations shared between the enclosing function and inner closure.",
            ),
        ],
        practice_problems=[
            "LeetCode 227 / 772 — Basic Calculator II & III (implement cleanly with a 40-line Pratt parser!).",
            "Extend `eval_stack_vm` with `JMP`, `JMP_IF_FALSE`, and local variable slots.",
            "Write a 30-line tri-color Mark-Sweep GC over a Python dict-graph of object IDs.",
        ],
        tags=["compilers", "crafting-interpreters", "pratt-parsing", "bytecode-vm", "gc"],
    ),
]

DSA_PATTERNS: list[StudyUnit] = [
    StudyUnit(
        id="dsa-sliding-window-invariants",
        track="DSA & Competitive Programming",
        kind="dsa_pattern",
        title="Sliding Window & Two-Pointer Invariants (Variable Window + Freq Maps)",
        source_book="CP-Algorithms & Competitive Programmer's Handbook (Two Pointers)",
        estimated_minutes=12,
        intuition=(
            "Whenever a problem asks for the longest/shortest/count of *contiguous* subarrays or "
            "substrings satisfying a monotonic constraint (adding elements only increases cost; "
            "removing elements only decreases cost), brute force checks O(N²) pairs unnecessarily. "
            "By expanding the right pointer `r` one step at a time and advancing the left pointer `l` "
            "only as needed to restore validity, each pointer moves at most N times—collapsing "
            "O(N²) to O(N) amortized."
        ),
        invariant=(
            "At the end of every outer iteration `r`, `[l..r]` is the LONGEST valid window ending "
            "at `r` (for max-length problems), OR we shrink `l` inside `while valid(l, r)` to record "
            "the SHORTEST valid window ending at `r` (for min-length problems)."
        ),
        complexity="Time: O(N) amortized (each index enters once via `r` and exits at most once via `l`) | Space: O(|Σ|) or O(K)",
        core_concepts=[
            "Monotonicity Requirement: Sliding window works ONLY when validity is monotonic under expansion/shrinking. Negative numbers in subarray sum break monotonicity → use Prefix Sum + HashMap (exact sum) or Prefix Sum + Monotonic Deque (shortest subarray ≥ K).",
            "At-Most-K Trick for Exact-K Counting: Counting subarrays with *exactly* K distinct elements is tricky directly, because shrinking loses valid subarrays. Instead compute `at_most(K) - at_most(K - 1)`! Inside `at_most(K)`, every valid `[l..r]` contributes `(r - l + 1)` subarrays ending at `r`.",
            "Frequency Map 'Missing/Formed' Counter: For Minimum Window Substring, maintain `need` map + integer `missing` (total chars still needed). Decrement `missing` only when `need[ch] > 0` before decrementing—giving O(1) validity checks instead of O(|Σ|) map comparisons.",
        ],
        ascii_diagram=(
            "Variable Window Expansion & Contraction (Longest Substring w/ <= 2 Distinct)\n"
            "  s =  e   c   e   b   a\n"
            "       l       r            freq={e:2, c:1}  valid -> len=3\n"
            "       l           r        freq={e:2, c:1, b:1} (3 distinct! shrink l)\n"
            "               l   r        freq={e:1, b:1}  valid -> len=2\n"
            "                   l   r    freq={b:1, a:1}  valid -> len=2"
        ),
        worked_example=(
            "Trace `subarrays_with_at_most_k_distinct([1, 2, 1, 2, 3], K=2)`:\n"
            "• r=0 (1): freq={1:1}, l=0 → +1 subarray ([1])\n"
            "• r=1 (2): freq={1:1, 2:1}, l=0 → +2 ([2], [1,2])\n"
            "• r=2 (1): freq={1:2, 2:1}, l=0 → +3 ([1], [2,1], [1,2,1])\n"
            "• r=3 (2): freq={1:2, 2:2}, l=0 → +4\n"
            "• r=4 (3): freq={1:2, 2:2, 3:1} → distinct=3 > 2 → advance l=0→1→2→3 → freq={2:1, 3:1}, l=3 → +2 ([3], [2,3])\n"
            "Total at_most(2) = 1+2+3+4+2 = 12. Subtract at_most(1) = 5 → exactly 2 distinct = 7!"
        ),
        python_code=(
            "from collections import defaultdict\n\n"
            "def count_exact_k_distinct(nums: list[int], k: int) -> int:\n"
            "    def at_most(limit: int) -> int:\n"
            "        if limit < 0:\n"
            "            return 0\n"
            "        freq: dict[int, int] = defaultdict(int)\n"
            "        left = distinct = total = 0\n"
            "        for right, x in enumerate(nums):\n"
            "            if freq[x] == 0:\n"
            "                distinct += 1\n"
            "            freq[x] += 1\n"
            "            while distinct > limit:\n"
            "                y = nums[left]\n"
            "                freq[y] -= 1\n"
            "                if freq[y] == 0:\n"
            "                    distinct -= 1\n"
            "                left += 1\n"
            "            total += right - left + 1\n"
            "        return total\n"
            "    return at_most(k) - at_most(k - 1)"
        ),
        cpp_code=(
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "long long atMostK(const vector<int>& a, int k) {\n"
            "    if (k < 0) return 0;\n"
            "    unordered_map<int, int> freq;\n"
            "    freq.reserve(a.size() * 2);\n"
            "    long long total = 0;\n"
            "    int left = 0, distinct = 0;\n"
            "    for (int right = 0; right < (int)a.size(); ++right) {\n"
            "        if (++freq[a[right]] == 1) ++distinct;\n"
            "        while (distinct > k) {\n"
            "            if (--freq[a[left++]] == 0) --distinct;\n"
            "        }\n"
            "        total += (right - left + 1);\n"
            "    }\n"
            "    return total;\n"
            "}\n"
            "long long exactK(const vector<int>& a, int k) { return atMostK(a, k) - atMostK(a, k - 1); }"
        ),
        common_pitfalls=[
            "Applying sliding window when array contains negative numbers (breaks monotonicity of subarray sum).",
            "Overflowing 32-bit `int` in C++ when summing `(right - left + 1)` — up to N*(N+1)/2 ≈ 5e9 for N=1e5! Always use `long long`.",
            "Leaving zero-count keys inside `dict`/`unordered_map` and using `len(freq)` as distinct count instead of maintaining an explicit `distinct` counter.",
        ],
        active_recall=[
            QA(
                question="Why does `at_most(K) - at_most(K - 1)` work for counting subarrays with exactly K distinct elements?",
                answer="Because the set of subarrays with ≤ K distinct elements is the disjoint union of (≤ K-1) and (= K). And `at_most(K)` is monotonic, so every valid window `[l..r]` cleanly yields `r - l + 1` valid subarrays ending at `r`.",
            ),
            QA(
                question="When does a standard two-pointer sliding window FAIL on subarray sum problems, and what replaces it?",
                answer="When negative numbers are present (expanding `r` can decrease sum; shrinking `l` can increase sum). Replace with Prefix Sums + HashMap (for exact sum == K) or Prefix Sums + Monotonic Deque (for shortest subarray with sum ≥ K).",
            ),
        ],
        practice_problems=[
            "LeetCode 76 — Minimum Window Substring (Hard, frequency + missing counter)",
            "LeetCode 992 — Subarrays with K Different Integers (Hard, atMost(K) - atMost(K-1))",
            "Codeforces 1692E — Binary Deque (1200, longest subarray with sum == S)",
        ],
        tags=["dsa", "sliding-window", "two-pointers", "leetcode", "codeforces"],
    ),
    StudyUnit(
        id="dsa-binary-search-on-answer",
        track="DSA & Competitive Programming",
        kind="dsa_pattern",
        title="Binary Search on the Answer (Monotonic Feasibility Predicates)",
        source_book="USACO Guide & Codeforces EDU (Binary Search Step 2–3)",
        estimated_minutes=12,
        intuition=(
            "Whenever a problem says 'minimize the maximum ...' or 'maximize the minimum ...', "
            "don't try to construct the optimal value directly. Flip the question into a YES/NO "
            "decision predicate `can(x)`: 'Is it possible to achieve answer ≤ x?' If `can(x)` is "
            "monotonic (`False, False, ..., False, True, True, ...`), binary search finds the exact "
            "boundary in O(log(Range) · T_check)—turning an impossible optimization into a greedy check."
        ),
        invariant=(
            "Half-open / bracketed invariant: Maintain `lo` ALWAYS invalid (`can(lo) == False`) "
            "and `hi` ALWAYS valid (`can(hi) == True`) for Minimize problems (or `lo` valid, `hi` "
            "invalid for Maximize). Loop `while hi - lo > 1` so there is ZERO chance of infinite loops!"
        ),
        complexity="Time: O(T_check · log(max_ans - min_ans)) | Space: O(1) extra beyond input",
        core_concepts=[
            "Two-Pointer Bracket Template (`lo` bad, `hi` good): Start with `lo = min_possible - 1` (guaranteed False) and `hi = max_possible` (guaranteed True). At every step `mid = lo + (hi - lo) // 2`, if `can(mid)` set `hi = mid`, else `lo = mid`. Terminates cleanly at `hi - lo == 1` with answer = `hi`!",
            "Maximize-the-Minimum Flip: Predicate is `True, True, ..., True, False, False`. Start `lo = min_possible` (guaranteed True), `hi = max_possible + 1` (guaranteed False). If `can(mid)` set `lo = mid`, else `hi = mid`. Answer = `lo`.",
            "Floating-Point Binary Search: Never loop `while hi - lo > 1e-9` (can infinite-loop due to IEEE-754 ULP exhaustion at large magnitudes!). Always run a fixed 80–100 iterations (`for _ in range(100):`), shrinking the interval by 2^{-100} < 10^{-30}.",
        ],
        ascii_diagram=(
            "Minimize-the-Maximum Predicate Space (e.g., Split Array Largest Sum)\n"
            "  Candidate x :  10   12   15   17  | 18   20   25\n"
            "  can(x)      :  F    F    F    F   |  T    T    T\n"
            "                                ^      ^\n"
            "                               lo     hi  (loop stops when hi - lo == 1; ans = hi)"
        ),
        worked_example=(
            "Aggressive Cows / Magnetic Force: Place k=3 cows in sorted stalls [1, 2, 4, 8, 9] maximizing min distance.\n"
            "• Predicate `can(d)`: Greedily place cow #1 at stalls[0]=1, next cow at first stall >= prev + d.\n"
            "• Bracket: `lo = 0` (True), `hi = 9` (False).\n"
            "  1. mid = 4 → stalls 1, 8 (only 2 cows < 3) → False → hi = 4.\n"
            "  2. mid = 2 → stalls 1, 4, 8 (3 cows) → True → lo = 2.\n"
            "  3. mid = 3 → stalls 1, 4, 8 (3 cows) → True → lo = 3.\n"
            "• `hi - lo == 1` → STOP! Optimal max-min distance = `lo = 3`."
        ),
        python_code=(
            "def split_array_min_largest_sum(nums: list[int], k: int) -> int:\n"
            "    \"\"\"Minimize the maximum subarray sum when splitting `nums` into `k` parts.\"\"\"\n"
            "    def can(cap: int) -> bool:\n"
            "        parts, running = 1, 0\n"
            "        for x in nums:\n"
            "            if running + x > cap:\n"
            "                parts += 1\n"
            "                running = x\n"
            "            else:\n"
            "                running += x\n"
            "        return parts <= k\n\n"
            "    lo = max(nums) - 1   # strictly impossible\n"
            "    hi = sum(nums)       # always possible\n"
            "    while hi - lo > 1:\n"
            "        mid = lo + (hi - lo) // 2\n"
            "        if can(mid):\n"
            "            hi = mid\n"
            "        else:\n"
            "            lo = mid\n"
            "    return hi"
        ),
        cpp_code=(
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "long long minMaxSubarraySum(const vector<long long>& a, int k) {\n"
            "    auto can = [&](long long cap) {\n"
            "        int parts = 1;\n"
            "        long long cur = 0;\n"
            "        for (long long x : a) {\n"
            "            if (cur + x > cap) { ++parts; cur = x; }\n"
            "            else cur += x;\n"
            "        }\n"
            "        return parts <= k;\n"
            "    };\n"
            "    long long lo = *max_element(a.begin(), a.end()) - 1;\n"
            "    long long hi = accumulate(a.begin(), a.end(), 0LL);\n"
            "    while (hi - lo > 1) {\n"
            "        long long mid = lo + (hi - lo) / 2;\n"
            "        if (can(mid)) hi = mid;\n"
            "        else lo = mid;\n"
            "    }\n"
            "    return hi;\n"
            "}"
        ),
        common_pitfalls=[
            "Integer overflow in C++ when computing `(lo + hi) / 2` or setting `hi = 1e18` when the answer can be `2e18`. Always use `lo + (hi - lo) / 2` and verify `can(hi)` is truly True (or `hi` safely exceeds max answer).",
            "Forgetting `max(nums)` lower bound: if `cap < max(nums)`, a single element exceeds `cap` and `can(cap)` could silently accept it if you don't check `x > cap` or set `lo = max(nums) - 1`.",
            "Using `while (hi - lo > 1e-9)` for real-valued binary search instead of fixed 100 iterations.",
        ],
        active_recall=[
            QA(
                question="Why is the `while (hi - lo > 1)` invariant template immune to classic binary search infinite loops?",
                answer="Because whenever `hi - lo >= 2`, `mid = lo + (hi - lo) // 2` is strictly between `lo` and `hi` (`lo < mid < hi`), guaranteeing the search interval strictly shrinks on every iteration.",
            ),
            QA(
                question="Why should floating-point binary search use a fixed iteration count (e.g. 100) instead of `while hi - lo > eps`?",
                answer="At large floating-point values (e.g. 1e10), the spacing between adjacent IEEE-754 `double`s can exceed `eps`, causing `mid == lo` or `mid == hi` forever.",
            ),
        ],
        practice_problems=[
            "LeetCode 410 — Split Array Largest Sum (Hard, classic minimize-the-maximum)",
            "LeetCode 1552 — Magnetic Force Between Two Balls (Medium, Aggressive Cows)",
            "Codeforces 1613C — Poisoned Dagger (1200, binary search on damage duration)",
        ],
        tags=["dsa", "binary-search", "greedy", "leetcode", "codeforces"],
    ),
    StudyUnit(
        id="dsa-trees-bst-invariants",
        track="DSA & Competitive Programming",
        kind="dsa_pattern",
        title="Trees & BST Structural Invariants (LCA, Diameter DP & Iterative DFS)",
        source_book="CP-Algorithms (Trees & Binary Lifting) & LeetCode Core Patterns",
        estimated_minutes=12,
        intuition=(
            "Every tree problem decomposes into one of two flows: Top-Down (passing parent/range "
            "constraints down, e.g., BST `(lo, hi)` bounds) or Bottom-Up Post-Order DP (children "
            "return a summary up to the parent, while a global accumulator captures paths that "
            "'bend' through the current node—like Tree Diameter and Max Path Sum)."
        ),
        invariant=(
            "1. BST Invariant: EVERY node in `u.left` is strictly `< u.val` and EVERY node in "
            "`u.right` is strictly `> u.val` (not just immediate children!).\n"
            "2. Post-Order Bend Invariant: Return the best *single downward chain* from `u` to its "
            "parent, while updating `best_global` using `left_chain + right_chain + u`."
        ),
        complexity="Time: O(N) single DFS (LCA with Binary Lifting: O(N log N) build, O(log N) query) | Space: O(H) stack (O(N) worst-case skewed tree)",
        core_concepts=[
            "Tree Diameter / Max Path Sum Split: A path cannot branch twice, so each node returns `max(0, left, right) + gain(u)` upward to its parent, while considering `left + right + gain(u)` as a complete path peaking at `u`.",
            "Single-Query LCA in O(N): Post-order DFS returns `u` if `u in {p, q}`. If both `left` and `right` are non-null, `u` is the LCA; otherwise bubble up whichever side is non-null.",
            "Iterative Post-Order / Avoiding RecursionError: On skewed trees of N = 2×10^5 in Python, default recursion limit (1000) crashes! Always use an explicit stack `(node, visited_flag)` or `sys.setrecursionlimit`—and in C++ competitive programming, iterative Euler tour + Binary Lifting handles 10^5 LCA queries cleanly.",
        ],
        ascii_diagram=(
            "Bottom-Up Tree DP (Diameter / Max Path Sum)\n"
            "           (u)  <-- global_ans = max(global_ans, L + R)\n"
            "          /   \\\n"
            "    L=2 /       \\ R=3     returns upward: 1 + max(L, R) = 4\n"
            "      (a)       (b)\n"
            "     /          / \\\n"
            "   (c)        (d) (e) -> (f)"
        ),
        worked_example=(
            "Validate BST trap on `[5, 4, 6, null, null, 3, 7]`:\n"
            "• Checking only `node.left.val < node.val < node.right.val` FAILS! Node 3 < 6 looks locally valid,\n"
            "  yet 3 sits in the right subtree of 5 (violating 3 > 5).\n"
            "• Passing `(lo, hi)` bounds:\n"
            "  root 5 gets (-inf, +inf) → right child 6 gets (5, +inf) → left child 3 gets (5, 6) → 3 <= 5 → FALSE!"
        ),
        python_code=(
            "from dataclasses import dataclass\n\n"
            "@dataclass\n"
            "class TreeNode:\n"
            "    val: int\n"
            "    left: 'TreeNode | None' = None\n"
            "    right: 'TreeNode | None' = None\n\n"
            "def tree_diameter_and_lca(root: TreeNode | None, p: int, q: int) -> tuple[int, int | None]:\n"
            "    best_diam = 0\n"
            "    def height(node: TreeNode | None) -> int:\n"
            "        nonlocal best_diam\n"
            "        if not node:\n"
            "            return 0\n"
            "        lh, rh = height(node.left), height(node.right)\n"
            "        best_diam = max(best_diam, lh + rh)\n"
            "        return 1 + max(lh, rh)\n\n"
            "    def lca(node: TreeNode | None) -> TreeNode | None:\n"
            "        if not node or node.val == p or node.val == q:\n"
            "            return node\n"
            "        left_hit, right_hit = lca(node.left), lca(node.right)\n"
            "        if left_hit and right_hit:\n"
            "            return node\n"
            "        return left_hit or right_hit\n\n"
            "    height(root)\n"
            "    anc = lca(root)\n"
            "    return best_diam, (anc.val if anc else None)"
        ),
        cpp_code=(
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "// Tree Diameter via 2-BFS (handles N=2e5 with zero recursion stack overflow)\n"
            "pair<int, int> farthest(int start, const vector<vector<int>>& g) {\n"
            "    int n = g.size();\n"
            "    vector<int> dist(n, -1);\n"
            "    queue<int> q;\n"
            "    q.push(start); dist[start] = 0;\n"
            "    int best = start;\n"
            "    while (!q.empty()) {\n"
            "        int u = q.front(); q.pop();\n"
            "        if (dist[u] > dist[best]) best = u;\n"
            "        for (int v : g[u]) if (dist[v] == -1) {\n"
            "            dist[v] = dist[u] + 1;\n"
            "            q.push(v);\n"
            "        }\n"
            "    }\n"
            "    return {best, dist[best]};\n"
            "}\n"
            "int treeDiameter(const vector<vector<int>>& g) {\n"
            "    auto [u, _] = farthest(0, g);\n"
            "    return farthest(u, g).second;\n"
            "}"
        ),
        common_pitfalls=[
            "Validating a BST by comparing only immediate children instead of propagating `(lo, hi)` bounds or verifying strictly increasing in-order traversal.",
            "Returning a bent path (`left + right + node.val`) upward in Binary Tree Maximum Path Sum instead of a single downward chain (`max(left, right) + node.val`).",
            "Stack overflow on degenerate line-trees of 2×10^5 nodes in Python/C++ recursive DFS.",
        ],
        active_recall=[
            QA(
                question="Why does the 2-BFS diameter algorithm fail on trees with negative edge weights?",
                answer="Because BFS relies on all edges being positive (the farthest node from an arbitrary start must be an endpoint of a diameter only when edge weights ≥ 0). With negative weights, use Bottom-Up Tree DP instead.",
            ),
            QA(
                question="In Binary Lifting LCA, how do you answer `lca(u, v)` in O(log N) time?",
                answer="Precompute `up[u][j]` = 2^j-th ancestor of `u`. Equalize depths by lifting the deeper node using binary decomposition of `depth[u] - depth[v]`; if `u == v` return `u`; otherwise lift both for `j = LOG..0` whenever `up[u][j] != up[v][j]`, then return `up[u][0]`.",
            ),
        ],
        practice_problems=[
            "LeetCode 124 — Binary Tree Maximum Path Sum (Hard, bottom-up bend DP)",
            "LeetCode 236 — Lowest Common Ancestor of a Binary Tree (Medium)",
            "CSES 1131 — Tree Diameter (Standard 2-BFS / Tree DP)",
        ],
        tags=["dsa", "trees", "bst", "lca", "tree-dp"],
    ),
    StudyUnit(
        id="dsa-graph-shortest-paths",
        track="DSA & Competitive Programming",
        kind="dsa_pattern",
        title="Graph Traversal & Shortest Paths (Multi-Source BFS, 0-1 BFS & Dijkstra)",
        source_book="CP-Algorithms (BFS, 0-1 BFS, Dijkstra on Sparse Graphs)",
        estimated_minutes=12,
        intuition=(
            "Choosing the right shortest-path algorithm is a simple edge-weight decision tree: "
            "all weights = 1 → BFS in O(V+E); weights ∈ {0, 1} → 0-1 BFS with a deque in O(V+E) "
            "(push 0-weight neighbors to front, 1-weight to back); non-negative weights → Dijkstra "
            "with a min-heap in O((V+E) log V); negative weights → Bellman-Ford / SPFA. For 'distance "
            "from the nearest X' problems, seed ALL sources into the BFS queue simultaneously at "
            "distance 0 (Multi-Source BFS) instead of running BFS from every cell!"
        ),
        invariant=(
            "Dijkstra Invariant: When `(d, u)` is popped from the min-heap with `d == dist[u]`, "
            "`dist[u]` is FINAL and optimal—because every other unvisited vertex has tentative "
            "distance ≥ d, and all edge weights are ≥ 0."
        ),
        complexity="Multi-Source / 0-1 BFS: O(V + E) | Dijkstra (binary heap): O((V + E) log V)",
        core_concepts=[
            "Lazy Deletion in Dijkstra (CRITICAL): Standard `heapq`/`priority_queue` lacks `decrease_key`. Instead push duplicates and immediately skip stale entries via `if d != dist[u]: continue`! Omitting this check turns dense graphs into O(E²) TLE.",
            "0-1 BFS Deque Trick: Maintains the exact same sorted-distance invariant as Dijkstra without any log factor! Whenever relaxing a 0-weight edge improves `dist[v]`, `push_front(v)`; for a 1-weight edge, `push_back(v)`.",
            "Multi-Source BFS Virtual Super-Node: Putting all rotten oranges / fire cells / 0-cells into the queue at t=0 is mathematically identical to adding a virtual root with 0-weight edges to every source.",
            "State-Space Graphs: When a problem adds 'you may break at most K walls' or 'you have a 50% discount coupon', expand the vertex from `u` to `(u, remaining_k)` and run standard BFS/Dijkstra!",
        ],
        ascii_diagram=(
            "Shortest-Path Decision Tree\n"
            "  Edge weights?\n"
            "   ├── All 1          ──> Standard / Multi-Source BFS (queue)     O(V + E)\n"
            "   ├── Only {0, 1}    ──> 0-1 BFS (deque: 0->front, 1->back)      O(V + E)\n"
            "   ├── All >= 0       ──> Dijkstra (min-heap + stale check!)      O((V+E) log V)\n"
            "   └── Any < 0        ──> Bellman-Ford (V-1 relaxations)          O(V * E)"
        ),
        worked_example=(
            "Why Dijkstra breaks with a single negative edge:\n"
            "Graph: A --(2)--> B,  A --(5)--> C,  C --(-10)--> B.\n"
            "1. Pop A (d=0): relax B=2, C=5.\n"
            "2. Pop B (d=2): Dijkstra finalizes B=2!\n"
            "3. Pop C (d=5): discovers path A→C→B = -5 < 2. A finalized-visited guard misses it; without a guard,\n"
            "   chains of negative triangles can re-expand nodes exponentially!"
        ),
        python_code=(
            "import heapq\n"
            "from collections import deque\n\n"
            "def dijkstra(n: int, adj: list[list[tuple[int, int]]], src: int) -> list[int]:\n"
            "    INF = 10**18\n"
            "    dist = [INF] * n\n"
            "    dist[src] = 0\n"
            "    pq: list[tuple[int, int]] = [(0, src)]\n"
            "    while pq:\n"
            "        d, u = heapq.heappop(pq)\n"
            "        if d != dist[u]:  # critical stale-entry guard\n"
            "            continue\n"
            "        for v, w in adj[u]:\n"
            "            nd = d + w\n"
            "            if nd < dist[v]:\n"
            "                dist[v] = nd\n"
            "                heapq.heappush(pq, (nd, v))\n"
            "    return dist\n\n"
            "def bfs_01(n: int, adj: list[list[tuple[int, int]]], src: int) -> list[int]:\n"
            "    INF = 10**18\n"
            "    dist = [INF] * n\n"
            "    dist[src] = 0\n"
            "    dq: deque[int] = deque([src])\n"
            "    while dq:\n"
            "        u = dq.popleft()\n"
            "        for v, w in adj[u]:\n"
            "            if dist[u] + w < dist[v]:\n"
            "                dist[v] = dist[u] + w\n"
            "                if w == 0:\n"
            "                    dq.appendleft(v)\n"
            "                else:\n"
            "                    dq.append(v)\n"
            "    return dist"
        ),
        cpp_code=(
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "vector<long long> dijkstra(int n, const vector<vector<pair<int,int>>>& adj, int src) {\n"
            "    const long long INF = 4e18;\n"
            "    vector<long long> dist(n, INF);\n"
            "    using P = pair<long long, int>;\n"
            "    priority_queue<P, vector<P>, greater<P>> pq;\n"
            "    dist[src] = 0;\n"
            "    pq.push({0, src});\n"
            "    while (!pq.empty()) {\n"
            "        auto [d, u] = pq.top(); pq.pop();\n"
            "        if (d != dist[u]) continue;\n"
            "        for (auto [v, w] : adj[u]) {\n"
            "            if (d + w < dist[v]) {\n"
            "                dist[v] = d + w;\n"
            "                pq.push({dist[v], v});\n"
            "            }\n"
            "        }\n"
            "    }\n"
            "    return dist;\n"
            "}"
        ),
        common_pitfalls=[
            "Forgetting `if (d != dist[u]) continue;` in Dijkstra—causes TLE on Codeforces anti-Dijkstra graphs.",
            "Marking a node `visited` on POP instead of on PUSH in standard BFS (duplicates explode queue size on grids!). In Dijkstra, mark/check on POP; in unweighted BFS, mark on PUSH.",
            "Using `int` (2e9) for `INF` when path length can reach N × 10^9 ≈ 10^14. Always use `long long` with `INF = 4e18`.",
        ],
        active_recall=[
            QA(
                question="In unweighted BFS you mark `visited` on PUSH, whereas in Dijkstra you finalize on POP. Why?",
                answer="In unweighted BFS, the first time a node is pushed is guaranteed to be via the shortest hop count, so marking on push prevents redundant enqueues. In Dijkstra, a node may be pushed with a suboptimal weight first and improved later, so only the smallest popped distance is final.",
            ),
            QA(
                question="Why does 0-1 BFS maintain valid shortest-path order using only a deque?",
                answer="At any point, the deque contains vertices at distance `d` (front block) followed by `d+1` (back block). A 0-edge keeps distance `d` (goes to front); a 1-edge produces `d+1` (goes to back), preserving monotonic pop order.",
            ),
        ],
        practice_problems=[
            "LeetCode 1368 — Minimum Cost to Make at Least One Valid Path in a Grid (Hard, 0-1 BFS)",
            "LeetCode 994 — Rotting Oranges (Medium, Multi-Source BFS)",
            "Codeforces 20C — Dijkstra? (1900, classic Dijkstra + parent path reconstruction)",
        ],
        tags=["dsa", "graphs", "bfs", "dijkstra", "01-bfs"],
    ),
    StudyUnit(
        id="dsa-monotonic-stack-deque",
        track="DSA & Competitive Programming",
        kind="dsa_pattern",
        title="Monotonic Stack & Monotonic Deque (NGE, Histogram & Sliding Max)",
        source_book="Competitive Programmer's Handbook (Nearest Smaller Elements & Sliding Window Min)",
        estimated_minutes=12,
        intuition=(
            "Whenever you scan an array and ask 'for each index i, what is the nearest element to "
            "the left/right that is strictly smaller/greater?', any older element that is already "
            "dominated by a newer, better element can NEVER be the answer for future indices. "
            "Maintaining a stack (or deque for windowed bounds) in strictly monotonic order discards "
            "dominated elements immediately—each index is pushed once and popped at most once: O(N) total."
        ),
        invariant=(
            "1. Monotonic Stack (Next Greater): Stack stores indices whose values are strictly "
            "DECREASING from bottom to top. Popping `idx` when `a[i] > a[idx]` immediately discovers "
            "that `i` is the Next Greater Element for `idx`.\n"
            "2. Monotonic Deque (Sliding Window Max): Deque stores indices within `[i-k+1..i]` with "
            "strictly DECREASING values; `dq[0]` is ALWAYS the current window maximum."
        ),
        complexity="Time: O(N) amortized (≤ 2N push/pop ops) | Space: O(N) stack or O(K) deque",
        core_concepts=[
            "Contribution Technique (Sum of Subarray Minimums): Instead of enumerating O(N²) subarrays, ask: 'In how many subarrays is `a[i]` the minimum?' Find `prev_less[i]` (strict `<`) and `next_less_eq[i]` (`<=`). Answer += `a[i] * (i - prev_less[i]) * (next_less_eq[i] - i)`. Using strict `<` on one side and `<=` on the other prevents double-counting equal elements!",
            "Largest Rectangle in Histogram: Append a sentinel `0` height at the end to flush every remaining bar! When bar `h` pops `top` from an increasing stack, `top`'s right boundary is `i` and its left boundary is the new `stack[-1]` (or `-1`), so width = `i - left - 1`.",
            "Monotonic Deque Order of Operations: (1) Evict expired front index if `dq[0] <= i - k`; (2) Pop dominated back indices while `a[dq[-1]] <= a[i]`; (3) Append `i`; (4) Record `a[dq[0]]` once `i >= k - 1`.",
        ],
        ascii_diagram=(
            "Largest Rectangle in Histogram: heights = [2, 1, 5, 6, 2, 3, 0]\n"
            "  i=2 (h=5): stack=[1(1), 2(5)]\n"
            "  i=3 (h=6): stack=[1(1), 2(5), 3(6)]\n"
            "  i=4 (h=2): pop 3(6) -> width = 4 - 2 - 1 = 1 -> area = 6\n"
            "             pop 2(5) -> width = 4 - 1 - 1 = 2 -> area = 10  <-- MAX!\n"
            "             push 4(2) -> stack=[1(1), 4(2)]"
        ),
        worked_example=(
            "Sliding Window Maximum for `a = [1, 3, -1, -3, 5, 3, 6, 7]`, `k = 3`:\n"
            "• i=0 (1): dq=[0(1)]\n"
            "• i=1 (3): pop 0(1) since 1<=3 → dq=[1(3)]\n"
            "• i=2 (-1): dq=[1(3), 2(-1)] → out: 3\n"
            "• i=3 (-3): dq=[1(3), 2(-1), 3(-3)] → out: 3\n"
            "• i=4 (5): evict 1(<=4-3), pop 3,2 → dq=[4(5)] → out: 5\n"
            "• i=5 (3): dq=[4(5), 5(3)] → out: 5\n"
            "• i=6 (6): pop 5,4 → dq=[6(6)] → out: 6\n"
            "• i=7 (7): pop 6 → dq=[7(7)] → out: 7. Result = [3, 3, 5, 5, 6, 7]."
        ),
        python_code=(
            "from collections import deque\n\n"
            "def largest_rectangle_histogram(heights: list[int]) -> int:\n"
            "    stack: list[int] = []  # increasing heights\n"
            "    best = 0\n"
            "    for i, h in enumerate(heights + [0]):\n"
            "        while stack and heights[stack[-1]] > h:\n"
            "            top_h = heights[stack.pop()]\n"
            "            left = stack[-1] if stack else -1\n"
            "            best = max(best, top_h * (i - left - 1))\n"
            "        stack.append(i)\n"
            "    return best\n\n"
            "def sliding_window_max(nums: list[int], k: int) -> list[int]:\n"
            "    dq: deque[int] = deque()\n"
            "    out: list[int] = []\n"
            "    for i, x in enumerate(nums):\n"
            "        if dq and dq[0] <= i - k:\n"
            "            dq.popleft()\n"
            "        while dq and nums[dq[-1]] <= x:\n"
            "            dq.pop()\n"
            "        dq.append(i)\n"
            "        if i >= k - 1:\n"
            "            out.append(nums[dq[0]])\n"
            "    return out"
        ),
        cpp_code=(
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "vector<int> slidingWindowMax(const vector<int>& a, int k) {\n"
            "    deque<int> dq;\n"
            "    vector<int> ans;\n"
            "    ans.reserve(a.size() - k + 1);\n"
            "    for (int i = 0; i < (int)a.size(); ++i) {\n"
            "        if (!dq.empty() && dq.front() <= i - k) dq.pop_front();\n"
            "        while (!dq.empty() && a[dq.back()] <= a[i]) dq.pop_back();\n"
            "        dq.push_back(i);\n"
            "        if (i >= k - 1) ans.push_back(a[dq.front()]);\n"
            "    }\n"
            "    return ans;\n"
            "}"
        ),
        common_pitfalls=[
            "Storing VALUES instead of INDICES on the stack/deque—you almost always need indices to compute widths or check window expiration (`dq[0] <= i - k`).",
            "Double-counting equal elements in Sum of Subarray Minimums: make one boundary strict (`<`) and the other non-strict (`<=`) so tie-breaking is unique.",
            "Forgetting the trailing sentinel `0` in Largest Rectangle in Histogram, leaving bars stranded on the stack at loop end.",
        ],
        active_recall=[
            QA(
                question="How do you prevent double-counting duplicate minimums in 'Sum of Subarray Minimums'?",
                answer="Break ties asymmetrically: find the nearest strictly smaller element on the left (`<`) and the nearest smaller-or-equal element on the right (`<=`). Each subarray's minimum is then uniquely attributed to its leftmost occurrence.",
            ),
            QA(
                question="Why is a monotonic stack O(N) even though it has a `while` loop nested inside a `for` loop?",
                answer="Each of the N elements is pushed onto the stack exactly once and popped at most once, so the total number of `while` iterations across the entire algorithm is bounded by N.",
            ),
        ],
        practice_problems=[
            "LeetCode 84 — Largest Rectangle in Histogram (Hard, increasing stack + sentinel 0)",
            "LeetCode 239 — Sliding Window Maximum (Hard, monotonic deque)",
            "LeetCode 907 — Sum of Subarray Minimums (Medium, contribution technique + tie-breaking)",
        ],
        tags=["dsa", "monotonic-stack", "monotonic-deque", "leetcode"],
    ),
    StudyUnit(
        id="dsa-dp-state-design-compression",
        track="DSA & Competitive Programming",
        kind="dsa_pattern",
        title="Dynamic Programming State Design & Space Compression (Knapsack / Bitmask)",
        source_book="AtCoder Educational DP Contest & Competitive Programmer's Handbook (Ch. 7)",
        estimated_minutes=12,
        intuition=(
            "DP is never about memorizing tables—it is about designing a minimal STATE that makes "
            "the future independent of the past (Markov property). Once your recurrence is DAG-acyclic, "
            "compressing space is mechanical: if `dp[i]` depends only on `dp[i-1]`, drop the `i` "
            "dimension—and reverse the inner capacity loop for 0/1 Knapsack so each item is used at "
            "most once (or go forward for Unbounded Knapsack so items can repeat)."
        ),
        invariant=(
            "1. 0/1 Knapsack 1D Loop Order: Iterating `w` DOWNWARD from `W` to `wt[i]` guarantees "
            "`dp[w - wt[i]]` still holds the PREVIOUS row `i - 1` (at most 1 copy of item `i`).\n"
            "2. Unbounded Knapsack Loop Order: Iterating `w` UPWARD from `wt[i]` to `W` uses the "
            "CURRENT row `i` (unlimited copies of item `i`)."
        ),
        complexity="0/1 Knapsack: O(N·W) time, O(W) space | Bitmask TSP/Subset DP: O(N²·2^N) time, O(N·2^N) space",
        core_concepts=[
            "5-Step DP Design Framework: (1) Define `dp[state]` in plain English; (2) Identify transition choices; (3) Establish base cases & impossible sentinels (`-INF`/`+INF`); (4) Choose topological iteration order; (5) Compress memory if only last 1–2 layers are needed.",
            "Knapsack Loop-Order Trap (Combinations vs. Permutations): In Coin Change II (count *combinations*), put COINS in the outer loop and AMOUNT in the inner loop (each coin considered in canonical order). Swapping them counts *permutations* (1+2 and 2+1 separately)!",
            "Bitmask DP Trigger (`N <= 20`): Whenever you need to track WHICH subset of N items/cities has been visited, encode the subset as an N-bit integer `mask ∈ [0, 2^N)`. Transitions iterate over unset bits `j` where `(mask & (1 << j)) == 0` → `mask | (1 << j)`.",
        ],
        ascii_diagram=(
            "0/1 Knapsack 1D Compression (Why Reverse Loop Matters!)\n"
            "  Row i-1:  [ 0,  0,  3,  3,  3,  3 ]\n"
            "  Item wt=2, val=4:\n"
            "   REVERSE (w=5..2): reads dp[w-2] from Row i-1 -> [0, 0, 4, 4, 7, 7] (each item <= 1x)\n"
            "   FORWARD (w=2..5): reads UPDATED dp[w-2]      -> [0, 0, 4, 4, 8, 8] (UNBOUNDED!)"
        ),
        worked_example=(
            "Coin Change Combinations for `coins = [1, 2]`, `amount = 3`:\n"
            "• Outer=coins, Inner=amount (Combinations): `dp = [1, 0, 0, 0]`\n"
            "  - coin 1: `dp = [1, 1, 1, 1]`\n"
            "  - coin 2: `dp[2] += dp[0] (2)`, `dp[3] += dp[1] (2)` → Answer = 2 ({1,1,1}, {1,2}).\n"
            "• Outer=amount, Inner=coins (Permutations):\n"
            "  - amt 1: 1; amt 2: dp[1]+dp[0]=2; amt 3: dp[2]+dp[1]=3 ({1,1,1}, {1,2}, {2,1})!"
        ),
        python_code=(
            "def knapsack_01(weights: list[int], values: list[int], capacity: int) -> int:\n"
            "    dp = [0] * (capacity + 1)\n"
            "    for wt, val in zip(weights, values):\n"
            "        for w in range(capacity, wt - 1, -1):  # reverse -> 0/1\n"
            "            cand = dp[w - wt] + val\n"
            "            if cand > dp[w]:\n"
            "                dp[w] = cand\n"
            "    return dp[capacity]\n\n"
            "def tsp_bitmask(cost: list[list[int]]) -> int:\n"
            "    \"\"\"Minimum Hamiltonian cycle starting at node 0 for N <= 18.\"\"\"\n"
            "    n = len(cost)\n"
            "    INF = 10**15\n"
            "    dp = [[INF] * n for _ in range(1 << n)]\n"
            "    dp[1][0] = 0\n"
            "    for mask in range(1, 1 << n):\n"
            "        for u in range(n):\n"
            "            cur = dp[mask][u]\n"
            "            if cur == INF:\n"
            "                continue\n"
            "            for v in range(n):\n"
            "                if not (mask & (1 << v)):\n"
            "                    nxt = mask | (1 << v)\n"
            "                    dp[nxt][v] = min(dp[nxt][v], cur + cost[u][v])\n"
            "    full = (1 << n) - 1\n"
            "    return min(dp[full][u] + cost[u][0] for u in range(n))"
        ),
        cpp_code=(
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "long long knapsack01(const vector<int>& wt, const vector<long long>& val, int W) {\n"
            "    vector<long long> dp(W + 1, 0);\n"
            "    for (size_t i = 0; i < wt.size(); ++i) {\n"
            "        for (int w = W; w >= wt[i]; --w) {\n"
            "            dp[w] = max(dp[w], dp[w - wt[i]] + val[i]);\n"
            "        }\n"
            "    }\n"
            "    return dp[W];\n"
            "}"
        ),
        common_pitfalls=[
            "Iterating capacity forward in 1D 0/1 Knapsack—silently turns it into Unbounded Knapsack!",
            "Initializing 'unreachable' DP states to `0` instead of `-INF` when maximizing with negative values or exact-sum constraints.",
            "In AtCoder Knapsack 2 (W ≤ 10^9, Σv_i ≤ 10^5), swapping state and value: let `dp[v]` = minimum weight to achieve exact value `v`!",
        ],
        active_recall=[
            QA(
                question="What happens if `W = 10^9` in 0/1 Knapsack, but `N <= 100` and each item's value `v_i <= 1000`?",
                answer="Swap the state and DP value! Define `dp[val]` = minimum total weight needed to reach value `val` (up to 10^5). Time becomes O(N · Σv_i) ≈ 10^7, and the answer is the largest `val` with `dp[val] <= W`.",
            ),
            QA(
                question="How does loop order change Coin Change between combinations and permutations?",
                answer="Outer loop over coins, inner loop over target amount counts combinations (canonical coin order). Outer loop over amount, inner loop over coins counts ordered permutations.",
            ),
        ],
        practice_problems=[
            "LeetCode 416 — Partition Equal Subset Sum (Medium, 1D 0/1 knapsack / bitset)",
            "LeetCode 518 — Coin Change II (Medium, combination loop order)",
            "AtCoder Educational DP Contest — E: Knapsack 2 & O: Matching (Bitmask DP)",
        ],
        tags=["dsa", "dp", "knapsack", "bitmask-dp", "codeforces", "atcoder"],
    ),
]

INTERVIEW_DRILLS: list[StudyUnit] = [
    StudyUnit(
        id="int-os-process-thread-deadlock",
        track="SWE Core Interview",
        kind="interview_drill",
        title="Process vs. Thread, Context Switch Cost & Mutex vs. Semaphore",
        source_book="SWE Systems Interview Drill — OS Concurrency",
        estimated_minutes=8,
        intuition=(
            "Interviewers ask 'Process vs. Thread' not for textbook definitions, but to test "
            "whether you know WHAT is shared, WHAT makes context switches expensive (cold L1/L2 "
            "caches and TLB misses—not just saving registers!), and how to prevent deadlocks in "
            "production code."
        ),
        core_concepts=[
            "Memory Sharing Boundary: Processes have isolated virtual address spaces (separate page tables, heap, file descriptor tables). Threads within a process share heap, code, globals, and open FDs, but each thread gets its OWN stack, registers, and program counter.",
            "Real Cost of Context Switching: Direct cost (saving registers, kernel trap) is ~1–2 µs. Indirect cost (polluting L1/L2 caches, branch predictor, and—for processes—switching CR3 page tables & causing TLB misses) can be 10–100× larger!",
            "Mutex vs. Binary Semaphore: A Mutex has OWNERSHIP—only the thread that locked it can unlock it (enabling Priority Inheritance). A Semaphore is a signaling counter without ownership—Thread A can `wait()` and Thread B can `post()` (great for producer-consumer slots).",
            "4 Coffman Deadlock Conditions: (1) Mutual Exclusion, (2) Hold and Wait, (3) No Preemption, (4) Circular Wait. Break Circular Wait in practice with Total Lock Ordering (always acquire locks in ascending ID order).",
        ],
        ascii_diagram=(
            "Process Address Space (2 Threads)\n"
            "  +-----------------------------------+\n"
            "  | Thread 1 Stack  | Thread 2 Stack  |  <-- PRIVATE per thread\n"
            "  +-----------------------------------+\n"
            "  |        Shared Heap & Globals      |  <-- SHARED (needs Mutex!)\n"
            "  |       Shared Code & Open FDs      |\n"
            "  +-----------------------------------+"
        ),
        worked_example=(
            "Classic Interview Trap — Bank Transfer Deadlock:\n"
            "`transfer(A, B, 100)` locks A then B, while `transfer(B, A, 50)` locks B then A → Deadlock!\n"
            "One-line fix: Lock in canonical address/ID order:\n"
            "`first, second = (A, B) if A.id < B.id else (B, A)` → Circular Wait is mathematically impossible!"
        ),
        common_pitfalls=[
            "Saying 'Python threads give multi-core CPU parallelism'—CPython's GIL allows only one thread to execute Python bytecode at a time (good for I/O concurrency; use `multiprocessing` or C/Rust extensions for CPU-bound work).",
            "Claiming a binary semaphore and a mutex are identical—forgetting ownership and priority inheritance.",
        ],
        active_recall=[
            QA(
                question="Why is a thread context switch faster than a process context switch?",
                answer="Threads in the same process share the same virtual address space (page table / CR3 register), avoiding a page-table switch and keeping TLB translations warm.",
            ),
            QA(
                question="Which Coffman deadlock condition is easiest to break in application code, and how?",
                answer="Circular Wait—by enforcing a global total ordering on lock acquisition (e.g., always lock lower resource ID before higher ID).",
            ),
        ],
        practice_problems=[
            "Explain why `spinlock` hurts performance on a single-core CPU or when holding a lock across I/O.",
            "LeetCode 1114 / 1115 — Print in Order & Print FooBar Alternately.",
        ],
        tags=["interview", "os", "concurrency", "mutex", "deadlock"],
    ),
    StudyUnit(
        id="int-db-sql-indexing-mvcc",
        track="SWE Core Interview",
        kind="interview_drill",
        title="SQL Composite Indexes, ACID Isolation Levels & Postgres MVCC",
        source_book="SWE Backend Interview Drill — Databases & Postgres Internals",
        estimated_minutes=8,
        intuition=(
            "Every backend interview eventually tests two things: why an index didn't get used "
            "(leftmost prefix rule + non-sargable predicates) and how real databases let readers "
            "and writers run concurrently without blocking each other (MVCC snapshots)."
        ),
        core_concepts=[
            "Leftmost Prefix Rule: A composite B-Tree index on `(user_id, status, created_at)` accelerates queries filtering on `(user_id)`, `(user_id, status)`, or `(user_id, status, created_at)`—but CANNOT use the index efficiently for `WHERE status = 'paid'` alone! Put equality columns BEFORE range columns.",
            "Covering Index (Index-Only Scan): Including selected columns via `CREATE INDEX ... INCLUDE (amount)` lets Postgres satisfy the query straight from the index without random heap-table lookups.",
            "SQL Isolation Anomalies: Read Committed prevents dirty reads (still allows non-repeatable reads); Repeatable Read prevents non-repeatable reads (in Postgres MVCC, snapshot isolation also prevents phantom reads, though write skew remains!); Serializable (SSI in Postgres) prevents write skew too.",
            "Postgres MVCC Internals: Rows store `xmin` (creating txid) and `xmax` (deleting/updating txid). `UPDATE` writes a new row version rather than overwriting in place—so readers NEVER block writers and writers NEVER block readers. `VACUUM` later reclaims dead tuples.",
        ],
        ascii_diagram=(
            "Composite Index (user_id, created_at)\n"
            "  WHERE user_id = 42 AND created_at > '2026-01-01'  --> INDEX RANGE SCAN (FAST)\n"
            "  WHERE created_at > '2026-01-01'                   --> SEQ SCAN (leftmost missing!)\n"
            "  WHERE LOWER(email) = 'a@b.com'                    --> SEQ SCAN (non-sargable func!)"
        ),
        worked_example=(
            "Write Skew under Snapshot Isolation (Repeatable Read):\n"
            "Invariant: At least 1 doctor must remain on-call. Currently Alice & Bob are both on-call.\n"
            "Tx1 (Alice) and Tx2 (Bob) both query `SELECT count(*) FROM oncall WHERE active = true` → both see 2!\n"
            "Tx1 sets Alice=false; Tx2 sets Bob=false. Both update disjoint rows so MVCC sees NO write-write conflict!\n"
            "Result: 0 doctors on-call! Fix: `SELECT ... FOR UPDATE` or `SERIALIZABLE` isolation."
        ),
        common_pitfalls=[
            "Wrapping an indexed column in a function (`WHERE YEAR(created_at) = 2026`) disables B-Tree lookup; rewrite as `created_at >= '2026-01-01' AND created_at < '2027-01-01'`.",
            "Adding indexes blindly to write-heavy tables: every `INSERT/UPDATE/DELETE` must update EVERY secondary index, hurting write throughput and bloat.",
        ],
        active_recall=[
            QA(
                question="Why should equality columns come BEFORE range columns in a composite B-Tree index?",
                answer="Once a B-Tree scan hits a range condition (e.g., `age > 20`), the subsequent columns are no longer sorted contiguously across the matched range, preventing further binary-search narrowing.",
            ),
            QA(
                question="In Postgres MVCC, how do readers avoid blocking writers during an `UPDATE`?",
                answer="Postgres keeps the old tuple (`xmax` set to updater's txid) and inserts a new tuple (`xmin` = updater's txid). Concurrent readers compare `xmin`/`xmax` against their transaction snapshot and read the old consistent version lock-free.",
            ),
        ],
        practice_problems=[
            "Run `EXPLAIN (ANALYZE, BUFFERS)` on a query before and after adding a covering index.",
            "Explain how a B-Tree index on a low-cardinality boolean column (`is_active`) can be slower than a sequential scan.",
        ],
        tags=["interview", "sql", "postgres", "mvcc", "indexing", "acid"],
    ),
    StudyUnit(
        id="int-ml-cv-edge-cases",
        track="AI & ML Interview",
        kind="interview_drill",
        title="ML/CV Real-World Traps: Data Leakage, Imbalance & PR vs. ROC-AUC",
        source_book="AI/ML Engineering Interview Drill — Practical Modeling & Evaluation",
        estimated_minutes=8,
        intuition=(
            "ML interviews for AI/ML interns rarely fail on textbook backprop—they fail when a "
            "candidate reports 99.4% accuracy on a 0.5% fraud dataset or fits `StandardScaler` "
            "before `train_test_split`. Mastering evaluation metrics, leakage prevention, and "
            "calibration separates engineers who ship real CV/ML models from notebook tinkerers."
        ),
        core_concepts=[
            "PR-AUC vs. ROC-AUC on Severe Imbalance: ROC plots TPR vs. FPR = FP / (FP + TN). When True Negatives are huge (e.g., 100k normal frames vs. 100 defects), even 1,000 false alarms yield FPR = 1% and ROC-AUC = 0.98—hiding a terrible 9% precision! Precision-Recall (PR-AUC) ignores TN and immediately exposes false-alarm floods.",
            "Subtle Data Leakage Sources: (1) Fitting scaler/imputer/TF-IDF on full dataset before CV split; (2) Random frame-level split on video/medical imaging (near-duplicate adjacent frames or same patient appear in train & test → use GroupKFold by patient/video!); (3) Target-encoded features computed outside fold.",
            "Probability Calibration: Neural nets (especially ResNets/ViTs trained with cross-entropy + label smoothing) are systematically overconfident—predicting p=0.95 when true accuracy is 75%. Measure with Expected Calibration Error (ECE) and fix post-hoc with Temperature Scaling (`softmax(z / T)` fitted on a held-out val set).",
            "CV Object Detection Metrics (YOLO/Faster-RCNN): Understand IoU threshold, Precision-Recall curve per class, AP@0.5 vs. COCO mAP@[0.5:0.95], and Non-Maximum Suppression (NMS) failure on crowded/overlapping objects.",
        ],
        ascii_diagram=(
            "Why ROC Lies on 1:1000 Imbalance (100 positives, 100,000 negatives)\n"
            "  Model predicts: TP = 90, FN = 10, FP = 900, TN = 99,100\n"
            "   TPR (Recall) = 90/100     = 0.90  |  FPR = 900/100,000 = 0.009  -> ROC looks AMAZING!\n"
            "   Precision    = 90/990     = 0.091 |  91% of alerts are FALSE!   -> PR-AUC catches it!"
        ),
        worked_example=(
            "Interview Scenario: Your medical X-ray CNN gets 99.2% validation accuracy, yet drops to 74% at a new hospital.\n"
            "Structured diagnosis checklist:\n"
            "1. Patient/Scanner Leakage: Did the same patient's scans land in train & val? (Use GroupKFold.)\n"
            "2. Shortcut Learning: Did the model read hospital watermarks / portable-scanner tags instead of pathology? (Check Grad-CAM.)\n"
            "3. Covariate Shift: Different X-ray exposure/contrast distribution → apply domain-specific augmentations + test-time normalization."
        ),
        common_pitfalls=[
            "Applying SMOTE oversampling BEFORE train/validation split—creates synthetic duplicates shared across train and val, faking near-1.0 F1.",
            "Optimizing classification threshold at default 0.5 instead of sweeping threshold on validation PR curve against business FP/FN cost.",
        ],
        active_recall=[
            QA(
                question="Why is PR-AUC preferred over ROC-AUC when positive prevalence is 0.1%?",
                answer="ROC's false positive rate divides by (FP + TN), so massive True Negatives dilute large false-positive counts. Precision = TP/(TP+FP) never uses TN, directly reflecting false-alarm rate.",
            ),
            QA(
                question="How does Temperature Scaling calibrate a neural network without changing its top-1 accuracy?",
                answer="Dividing logits by a positive scalar T > 0 (`softmax(z/T)`) is strictly monotonic, so `argmax` (top-1 accuracy) is preserved while softening overconfident probabilities to minimize validation NLL.",
            ),
        ],
        practice_problems=[
            "Write a leakage-free `sklearn.pipeline.Pipeline` inside `StratifiedGroupKFold`.",
            "Implement Non-Maximum Suppression (NMS) and IoU in 20 lines of NumPy.",
        ],
        tags=["interview", "ai-ml", "computer-vision", "data-leakage", "metrics"],
    ),
    StudyUnit(
        id="int-sysdesign-rate-limiter",
        track="System Design Mini-Case",
        kind="interview_drill",
        title="System Design Mini-Case: Distributed Rate Limiter in Redis",
        source_book="System Design Interview Drill — API Gateway & Redis Lua",
        estimated_minutes=8,
        intuition=(
            "A rate limiter is the cleanest 15-minute system design question because it tests "
            "algorithm trade-offs (burstiness vs. memory), distributed race conditions, and "
            "failure modes (fail-open vs. fail-closed) all in one compact component."
        ),
        core_concepts=[
            "4 Core Algorithms: (1) Fixed Window Counter (tiny memory, but 2× burst spike at minute boundaries!); (2) Sliding Window Log (Redis ZSET of timestamps—exact, zero boundary burst, high memory O(R)); (3) Sliding Window Counter (weighted average of previous & current window—O(1) memory, ~0.003% error); (4) Token Bucket (refill rate `r`, burst capacity `b`—allows controlled bursts while enforcing steady rate).",
            "Solving Distributed Race Conditions: Doing `GET count` then `INCR count` across multiple API gateway instances causes check-then-act races! Fix: Execute the check + refill + decrement atomically inside a **Redis Lua script** (Redis executes Lua single-threaded and atomically).",
            "HTTP Response Contract: Return `429 Too Many Requests` with headers `X-RateLimit-Remaining`, `X-RateLimit-Limit`, and `Retry-After` so clients implement exponential backoff with jitter.",
            "Fail-Open vs. Fail-Closed: If Redis goes down, should you block all paying users (fail-closed, e.g., auth/payment brute-force protection) or let traffic pass with local in-memory fallback limits (fail-open, e.g., general read APIs)? Always discuss this explicitly!",
        ],
        ascii_diagram=(
            "Distributed Token Bucket (API Gateways -> Redis Lua Atomic Eval)\n"
            "  Client -> [API Gateway 1..N] --(EVALSHA lua_bucket key now rate cap)--> [Redis]\n"
            "               │                                                          │\n"
            "               ├── allowed=1 --> Forward to Backend Service               │\n"
            "               └── allowed=0 --> HTTP 429 + Retry-After header            │"
        ),
        worked_example=(
            "Back-of-the-Envelope Memory for 10M Active Users (Token Bucket in Redis):\n"
            "• Per user key: `rl:{user_id}` storing `{tokens: float, last_ts: int}` ≈ 64 bytes (+ Redis key overhead ≈ 120 bytes).\n"
            "• 10M users × 120 B ≈ 1.2 GB RAM — fits comfortably in a single Redis shard (or 3 shards for HA)!\n"
            "• Contrast Sliding Window Log at 100 req/min: 100 timestamps × 8 B × 10M ≈ 80+ GB RAM!"
        ),
        common_pitfalls=[
            "Forgetting clock skew across API servers: use Redis server time (`redis.call('TIME')`) inside Lua instead of client wall clocks.",
            "Not setting a TTL (`EXPIRE`) on rate-limit keys, slowly leaking Redis RAM for one-time IP addresses.",
        ],
        active_recall=[
            QA(
                question="What is the Fixed Window Counter boundary-burst bug, and how does Sliding Window Counter fix it in O(1) memory?",
                answer="If limit is 100/min, a user can send 100 requests at 00:59 and 100 at 01:01 (200 in 2 seconds). Sliding Window Counter approximates the rolling window as `prev_count * (1 - elapsed_frac) + curr_count` using just two integer counters.",
            ),
            QA(
                question="Why use a Redis Lua script instead of `GET` + `SET` from the API gateway?",
                answer="Network round-trips between `GET` and `SET` allow concurrent gateway nodes to read the same stale token count and over-admit requests. A Lua script runs atomically on Redis's single thread in one RTT.",
            ),
        ],
        practice_problems=[
            "Write a 15-line Python Token Bucket class with lazy refill (`now - last_ts`).",
            "How would you handle multi-region rate limiting without adding 150ms cross-region RTT to every request?",
        ],
        tags=["interview", "system-design", "redis", "rate-limiter", "distributed-systems"],
    ),
    StudyUnit(
        id="int-net-http2-tls-tcp-502",
        track="SWE Core Interview",
        kind="interview_drill",
        title="TLS 1.3 Handshake, HTTP/2 Multiplexing, TCP Congestion & 502 Errors",
        source_book="SWE Networking Interview Drill — Full Request Lifecycle",
        estimated_minutes=8,
        intuition=(
            "Tracing 'what happens when you hit an HTTPS API' reveals deep systems literacy. "
            "Understanding RTT budgets (TCP 3-way + TLS 1.3 1-RTT), why HTTP/2 still suffers "
            "TCP head-of-line blocking (fixed by HTTP/3 QUIC over UDP), and how reverse proxies "
            "produce 502 vs. 504 errors makes you shine in backend and infra interviews."
        ),
        core_concepts=[
            "Connection Setup RTT Budget: TCP 3-way handshake (SYN, SYN-ACK, ACK) = 1 RTT before client sends data. TLS 1.2 needed 2 extra RTTs; TLS 1.3 cuts this to 1 RTT by sending Diffie-Hellman key shares inside `ClientHello` (and supports 0-RTT session resumption).",
            "HTTP/1.1 vs. HTTP/2 vs. HTTP/3: HTTP/1.1 suffered application-level Head-of-Line (HoL) blocking (fixed poorly by 6 parallel TCP connections). HTTP/2 multiplexes streams over ONE TCP connection + HPACK header compression—yet a single lost TCP packet stalls ALL HTTP/2 streams! HTTP/3 (QUIC over UDP) gives independent per-stream delivery.",
            "TCP Flow Control vs. Congestion Control: Flow Control (`rwnd`, receiver window) protects the *receiver's* buffer. Congestion Control (`cwnd`: Slow Start exponential growth → Congestion Avoidance AIMD → Fast Recovery) protects the *network*. Effective send window = `min(cwnd, rwnd)`.",
            "502 vs. 503 vs. 504 Debugging: 502 Bad Gateway = reverse proxy (Nginx/ALB) got an invalid/reset/closed response from upstream (e.g., upstream crashed, OOM-killed, or keep-alive idle-timeout race!). 503 = server overloaded/maintenance. 504 Gateway Timeout = upstream stayed alive but didn't respond within proxy timeout.",
        ],
        ascii_diagram=(
            "TCP + TLS 1.3 Setup (2 RTT total to first encrypted HTTP byte)\n"
            "  Client                          Server\n"
            "    |--- TCP SYN ------------------>|  (RTT 1)\n"
            "    |<-- TCP SYN-ACK ---------------|\n"
            "    |--- ACK + TLS ClientHello ---->|  (RTT 2: includes ECDHE key_share!)\n"
            "    |<-- ServerHello + Cert + Fin --|\n"
            "    |--- Finished + HTTP Request -->|  (App data flows!)"
        ),
        worked_example=(
            "Production Bug: Random 502 Bad Gateways under load between Nginx/ALB and Node/Gunicorn:\n"
            "• Cause: Keep-Alive timeout race! Upstream has `keepalive_timeout = 5s`, while the ALB/Nginx\n"
            "  pool keeps idle connections for `60s`. At t=5.001s, upstream sends TCP FIN right as ALB sends\n"
            "  a new HTTP request on that socket → upstream replies TCP RST → ALB returns `502 Bad Gateway`.\n"
            "• Fix: Always set upstream keep-alive timeout STRICTLY HIGHER than the load balancer's idle timeout."
        ),
        common_pitfalls=[
            "Saying TLS encrypts all bulk HTTP traffic with RSA asymmetric keys—asymmetric crypto (ECDHE/RSA) is ONLY used during the handshake to agree on a symmetric session key (AES-GCM / ChaCha20), which encrypts the payload.",
            "Confusing 502 (broken/invalid upstream response) with 504 (upstream timed out).",
        ],
        active_recall=[
            QA(
                question="Why did HTTP/3 move from TCP to QUIC over UDP when HTTP/2 already supported multiplexing?",
                answer="TCP delivers a single ordered byte stream, so losing one TCP packet stalls ALL multiplexed HTTP/2 streams until retransmission (transport-layer HoL blocking). QUIC implements independent encrypted streams over UDP so loss on stream A never stalls stream B.",
            ),
            QA(
                question="What is the difference between TCP Flow Control (`rwnd`) and Congestion Control (`cwnd`)?",
                answer="Flow control prevents a fast sender from overflowing the receiver's socket buffer (`rwnd` advertised in TCP headers). Congestion control prevents the sender from overloading intermediate network routers (`cwnd` adjusted on ACKs/packet loss).",
            ),
        ],
        practice_problems=[
            "Inspect a live TLS 1.3 handshake and cipher suite with `curl -vI https://example.com`.",
            "Explain how SYN cookies defend against SYN flood DoS attacks without allocating kernel state.",
        ],
        tags=["interview", "networking", "http2", "tls", "tcp", "502"],
    ),
    StudyUnit(
        id="int-dsa-linkedlist-floyd-proof",
        track="DSA & Interview Proof",
        kind="interview_drill",
        title="Linked List Fast/Slow Pointers, Floyd's Cycle Proof & In-Place Reversal",
        source_book="Coding Interview Drill — Pointer Manipulation & Mathematical Proofs",
        estimated_minutes=7,
        intuition=(
            "Anyone can memorize 'reset slow to head and walk both by 1 to find the cycle start', "
            "but top interviewers immediately follow up with: 'PROVE why they meet at the cycle "
            "entry!' Knowing the 3-line modular arithmetic proof—and never fumbling dummy-head "
            "pointer re-wiring—turns linked-list rounds into automatic strong hires."
        ),
        core_concepts=[
            "Floyd's Cycle Entry Proof: Let `a` = distance from head to cycle entry, `b` = distance from entry to meeting point, `c` = remaining cycle arc (`L = b + c`). When slow meets fast: slow traveled `a + b`, fast traveled `2(a + b) = a + b + kL` → `a + b = kL` → `a = (k - 1)L + c`! Walking 1 step at a time from `head` (`a` steps) and from meeting point (`c` steps + `k-1` full loops) MUST collide at the exact cycle entry.",
            "Finding the Middle Node (Even-Length Nuance): Starting `slow = fast = head`, `while fast and fast.next:` lands `slow` on the SECOND middle node (index n//2). For Merge Sort splitting, you need the FIRST middle node so 2-node lists split into 1+1 instead of infinite recursion → use `fast = head.next`!",
            "Dummy Sentinel Node Pattern: Whenever the head itself might be deleted, swapped, or reversed (e.g., Remove Nth From End, Reverse K-Group), allocate `dummy = ListNode(0, head)` so head has a uniform predecessor and zero special-case `if head is None` branches.",
        ],
        ascii_diagram=(
            "Floyd's Tortoise & Hare Proof\n"
            "  head ----( a )----> [Entry] ----( b )----> [Meet]\n"
            "                        ^                      |\n"
            "                        |_______( c )__________|\n"
            "  2(a + b) = a + b + k(b + c)  ==>  a = (k - 1)(b + c) + c"
        ),
        worked_example=(
            "In-Place Iterative Reversal (`1 -> 2 -> 3 -> None`) with 3 pointers (`prev`, `curr`, `nxt`):\n"
            "• Start: `prev = None`, `curr = 1`.\n"
            "• Step 1: save `nxt = 2`, point `1.next = None`, advance `prev = 1, curr = 2`.\n"
            "• Step 2: save `nxt = 3`, point `2.next = 1`, advance `prev = 2, curr = 3`.\n"
            "• Step 3: save `nxt = None`, point `3.next = 2`, advance `prev = 3, curr = None` → return `prev` (3).\n"
            "Mnemonic: Save `nxt`, Flip `curr.next`, Shift `prev`, Shift `curr`."
        ),
        python_code=(
            "def detect_cycle_entry(head):\n"
            "    slow = fast = head\n"
            "    while fast and fast.next:\n"
            "        slow = slow.next\n"
            "        fast = fast.next.next\n"
            "        if slow is fast:\n"
            "            slow = head\n"
            "            while slow is not fast:\n"
            "                slow = slow.next\n"
            "                fast = fast.next\n"
            "            return slow\n"
            "    return None"
        ),
        cpp_code=(
            "ListNode* reverseList(ListNode* head) {\n"
            "    ListNode *prev = nullptr, *curr = head;\n"
            "    while (curr) {\n"
            "        ListNode* nxt = curr->next;\n"
            "        curr->next = prev;\n"
            "        prev = curr;\n"
            "        curr = nxt;\n"
            "    }\n"
            "    return prev;\n"
            "}"
        ),
        common_pitfalls=[
            "Splitting a 2-node list in Merge Sort with `slow = fast = head` puts both nodes on the left half forever → always start `fast = head.next` when splitting!",
            "Dereferencing `fast.next.next` without checking BOTH `fast` and `fast.next` are non-null.",
            "Applying Floyd's Cycle Detection to LeetCode 287 (Find the Duplicate Number) by treating `nums[i]` as a next-pointer—forgetting that array index 0 is the head because values are in `[1..n]`.",
        ],
        active_recall=[
            QA(
                question="Prove algebraically why resetting one pointer to `head` after Floyd's meeting finds the exact cycle entry.",
                answer="Slow moves `a + b` and fast moves `2(a + b) = a + b + kL`, so `a + b = kL`, meaning `a = (k - 1)L + (L - b) = (k - 1)L + c`. Moving both pointers 1 step at a time from `head` and `meet` makes them arrive at the entry simultaneously after `a` steps.",
            ),
            QA(
                question="Why can LeetCode 287 (Find the Duplicate Number in O(1) space without modifying the array) be solved with Floyd's algorithm?",
                answer="Mapping `i -> nums[i]` for `n+1` numbers in `[1..n]` creates a functional graph starting at index 0 (in-degree 0) where the duplicate value has in-degree ≥ 2, making it the exact entry point of the cycle.",
            ),
        ],
        practice_problems=[
            "LeetCode 142 — Linked List Cycle II (Medium, Floyd's entry point)",
            "LeetCode 287 — Find the Duplicate Number (Medium, implicit Floyd cycle)",
            "LeetCode 25 — Reverse Nodes in k-Group (Hard, dummy sentinel + segment reversal)",
        ],
        tags=["interview", "linked-list", "floyd-cycle", "pointers", "proof"],
    ),
]


def get_builtin_curriculum() -> list[StudyUnit]:
    """Return all built-in study units across Book Chapters, DSA/CP, and Interview tracks."""
    return [*BOOK_CHAPTERS, *DSA_PATTERNS, *INTERVIEW_DRILLS]
