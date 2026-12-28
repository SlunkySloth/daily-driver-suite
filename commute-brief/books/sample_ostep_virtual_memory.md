# Virtual Memory: Address Spaces, Paging & Translation Lookaside Buffers

## Why Virtual Memory Exists

Early operating systems loaded one process at a time directly into physical RAM. As soon as multiprogramming arrived, keeping multiple processes in memory simultaneously created three hard problems:

- **Transparency**: Programs should not care where in physical RAM they live or whether another program sits next to them.
- **Efficiency**: Address translation must happen on almost every single CPU instruction fetch and load/store without burning cycles or wasting gigabytes on metadata.
- **Protection**: A bug in your C++ competitive programming binary must never corrupt the kernel or overwrite Firefox's heap.

The operating system solves all three by introducing an **address space**—an abstraction where every process sees a private, contiguous memory layout: code at the bottom, heap growing upward, and stack growing downward from the top.

## From Base-and-Bounds to Fixed-Size Paging

Simple hardware relocation (`physical = virtual + base`, bounded by `limit`) works for tiny workloads, but leaves huge empty gaps between heap and stack and creates **external fragmentation**—free physical RAM shattered into pockets too small for a new process.

**Paging** eliminates external fragmentation completely by slicing both virtual memory and physical memory into fixed-size units (typically **4 KiB**):

- Virtual memory is divided into **virtual pages** identified by a Virtual Page Number (**VPN**).
- Physical RAM is divided into **page frames** identified by a Physical Frame Number (**PFN**).
- The lower 12 bits (`2^12 = 4096`) form the **page offset**, which stays untouched during translation.

```text
Virtual Address (32-bit, 4 KiB pages):
[   VPN (20 bits)   |  Offset (12 bits)  ]
         |                    |
   Page Table Lookup          |
         v                    |
[   PFN (20 bits)   |  Offset (12 bits)  ]
```

## The Size Problem & Multi-Level Page Tables

A flat per-process page table on a 32-bit system with 4 KiB pages needs `2^20` entries × 4 bytes = **4 MiB** per process. On a 64-bit x86-64 system with 48-bit virtual addresses, a flat table would require `2^36` entries × 8 bytes = **512 GiB per process**!

Because real processes only allocate tiny islands at the bottom (code/heap) and top (stack/shared libraries), almost all entries in a flat table are invalid. A **multi-level page table** turns the flat array into a sparse radix tree:

1. A **Page Directory** holds pointers to sub-tables.
2. If an entire subtree of virtual addresses is unallocated, its directory entry is marked invalid and **zero RAM** is allocated for the leaf page table.
3. On x86-64, 4-level paging splits the 48-bit virtual address into `9 + 9 + 9 + 9 + 12` bits because `512 × 8 bytes = 4096 bytes`, making every table node fit cleanly inside one physical page frame.

## Making Translation Fast: The TLB

Multi-level paging solves space, yet creates a painful speed penalty: every memory instruction would now need 4 extra RAM accesses just to walk the page table before touching the actual byte!

Hardware fixes this with the **Translation Lookaside Buffer (TLB)**—a small, fully-associative, SRAM cache inside the MMU storing recent `VPN → PFN` mappings:

- **TLB Hit (~99% of accesses)**: Translation finishes in ~1 cycle in parallel with L1 cache indexing.
- **TLB Miss**: Hardware walks the 4-level page table (costing dozens to hundreds of cycles), inserts the translation into the TLB, and retries the instruction.
- **Spatial & Temporal Locality**: Iterating sequentially through a 4 KiB array triggers only **1 TLB miss** for the first element, followed by 1,023 TLB hits for the rest of the page. Striding by 4096 bytes (column-major traversal of a large matrix) defeats spatial locality and thrashes the TLB!

## Context Switches, ASID/PCID & Huge Pages

When the OS switches from Process A to Process B, virtual address `0x401000` maps to completely different physical frames. Historically, CPUs flushed the entire TLB on every context switch, causing a storm of cold misses. Modern architectures tag each TLB entry with a **PCID** (x86-64) or **ASID** (ARM) so multiple processes coexist safely in the TLB.

Finally, for memory-intensive workloads like PostgreSQL buffer pools or PyTorch model weights, **2 MiB Huge Pages** expand a 64-entry dTLB's reach from `256 KiB` to `128 MiB`—a 512× jump in TLB coverage.
