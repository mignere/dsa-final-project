# Catatan Laporan: CLI Virtual File Explorer

## 1. Ringkasan desain

Program adalah file explorer in-memory. Tidak ada akses ke disk asli. Semua
data disimpan di empat struktur data yang ditulis sendiri:

| Struktur | Isi | Kunci | Catatan |
| --- | --- | --- | --- |
| Hash table | `full path -> Node` | string path | separate chaining, hash FNV-1a buatan sendiri, resize saat load factor > 0.75 |
| BST | isi satu folder | nama entri | satu BST per folder, traversal in-order menghasilkan urutan ascending |
| B-tree | indeks global ukuran file | `(size, node_id)` | order dapat dikonfigurasi (minimal 3), split bottom-up, lazy deletion |
| Directed graph | edge containment dan symlink | `node_id` | adjacency list berupa `list`, bukan dict atau library graph |

Aturan sinkronisasi: hanya `explorer/filesystem.py` yang boleh mengubah
struktur data. `commands.py` hanya mem-parse input dan memformat output.
Setiap mutasi (`mkdir`, `touch`, `ln`, `rm`) memakai satu jalur commit yang
memperbarui keempat indeks sekaligus. `Explorer.validate()` memeriksa
keempat indeks dan dipanggil oleh test integrasi setelah **setiap** command.

Pemetaan data:

- `mkdir`: hash insert, BST insert, graph edge folder -> anak.
- `touch`: hash insert, BST insert, B-tree insert `(size, node_id)`, graph edge.
- `ln`: hash insert, BST insert, graph edge folder -> link, graph edge link -> target.
- `rm`: hash delete, BST delete, B-tree lazy delete (khusus file), graph
  `remove_node` yang juga menghapus edge masuk. Link yang menunjuk target
  terhapus otomatis menjadi broken karena resolusi memakai lookup path.

## 2. Tabel kompleksitas

| Struktur / operasi | Kompleksitas |
| --- | --- |
| Hash insert / lookup / delete | rata-rata O(1), terburuk O(n) |
| Hash resize | O(n) |
| BST insert / search / delete | O(h); rata-rata O(log n), terburuk O(n) |
| BST in-order traversal | O(n) |
| B-tree insert | O(log_m n) node, O(m) kerja per node |
| B-tree lazy delete | O(log_m n) node |
| B-tree range search | O(log_m n + k) untuk k hasil |
| Graph add / remove edge | O(d) dengan d = out-degree |
| Graph remove node | O(V + E) |
| Graph cycle detection | O(V + E) |
| `find` (B-tree) | O(log_m n + k) |
| `stat` (hash) | rata-rata O(1) |
| `ls` | O(entries) |
| `tree` | O(entri yang dikunjungi) |

## 3. Hasil eksperimen

Dijalankan dengan `python experiments/run_experiments.py` (Python 3.11.9,
Windows). Angka di bawah adalah output nyata, bukan estimasi. Counter
"visited" dihitung di dalam struktur data: `BST.search_counted` dan
`BTree.range_search` menaikkan `last_visited` untuk setiap node yang
diperiksa.

```
Experiment 1: BST with 1,000 names (seed 42)
insert order    height   avg visited   max visited  total visited
sorted            1000        500.50          1000         500500
random              21         12.15            21          12151

Experiment 2: B-tree range search 2000..5000 on 1000 sizes (seed 42)
 order  height  keys stored  results  nodes visited   time (ms)
     3       8         1000      308            239       0.105
    16       3         1000      308             33       0.042
   128       2         1000      308              5       0.070

Independent check: 308 of 1000 keys fall in the range.
```

## 4. Pembahasan

### 4.1 BST: input terurut vs acak

Input terurut menghasilkan BST yang seluruhnya miring ke kanan. Tingginya
sama dengan jumlah node, yaitu 1.000. Pencarian nama ke-i mengunjungi i node,
sehingga rata-rata kunjungan adalah (n+1)/2 = 500,5 dan total kunjungan
n(n+1)/2 = 500.500. Kedua angka itu muncul persis di output. Ini sesuai
Big-O terburuk BST: O(n) per operasi.

Input acak menghasilkan tinggi 21. Untuk 1.000 node, tinggi acak berada di
sekitar 2,99 log2 n ≈ 20,7, jadi 21 adalah nilai yang wajar. Rata-rata
kunjungan 12,15 mendekati 2 ln n ≈ 13,8. Artinya BST acak bekerja mendekati
O(log n).

Kesimpulan: BST tanpa penyeimbangan sangat sensitif terhadap urutan input.
Solusi yang mungkin adalah AVL atau red-black tree, tetapi itu di luar
lingkup proyek ini.

### 4.2 B-tree: pengaruh order

Dengan 1.000 key yang sama dan range 2000..5000 (308 hasil), jumlah node
yang dikunjungi turun saat order naik: 239 (order 3), 33 (order 16), dan 5
(order 128). Penyebabnya adalah tinggi pohon: 8, 3, dan 2. Range search
mengunjungi node di sepanjang batas range, jadi biayanya mengikuti
O(log_m n + k).

Order besar tidak selalu lebih cepat dalam waktu nyata. Satu node order 128
memindai sampai 127 key secara linear, sehingga 5 node besar bisa lebih
mahal daripada 33 node kecil. Output waktu menunjukkan 0,042 ms (order 16)
lebih kecil dari 0,070 ms (order 128), tetapi selisih sekecil itu adalah
noise pengukuran satu kali jalan, bukan bukti performa. Metrik yang
deterministik dan dapat dipercaya adalah jumlah node yang dikunjungi.

### 4.3 Hash table dan graph

Hash table melakukan resize saat load factor melewati 0,75. Test
`test_resize_when_load_factor_exceeds_limit` memasukkan 100 path dan
memastikan semua nilai masih dapat ditemukan setelah resize. Graph dipakai
untuk containment dan symlink; `find_cycle` adalah DFS iteratif sehingga
rantai 2.000 node tidak melewati batas rekursi Python.

## 5. Batasan yang diketahui

- `mkdir` dan `touch` menerima nama entri saja, bukan path bertingkat.
  `cd`, `stat`, `rm`, dan `ln` menerima path.
- B-tree memakai lazy deletion, sehingga key terhapus tetap memakan ruang.
  Program ini tidak melakukan rebuild, karena dataset tugas kecil.
- Symlink tidak diikuti oleh `cd`, `stat`, dan `ls`; hanya `tree
  --follow-links` yang mengikuti rantai symlink.
- Penghapusan folder hanya diizinkan jika folder kosong. Program tidak
  menyediakan `rm -r`.
- Order B-tree dipilih saat program mulai (`python main.py --order N`) dan
  tidak dapat diubah di tengah sesi.
