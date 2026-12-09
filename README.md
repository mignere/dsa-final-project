# CLI Virtual File Explorer

Ega's and Faadhel's DSA Final Project Repository.

| Anggota | NIM |
| --- | --- |
| Mukgot Ega Sahputra | 1519625002 |
| Faadhel Mubaarak | 1519625012 |


File explorer in-memory untuk tugas akhir Struktur Data & Algoritma.
Program tidak membaca atau mengubah disk asli. Semua isi file system hidup
di memori dan hilang saat program keluar.

Empat struktur data ditulis dari nol dengan standard library Python 3.10+:

| Struktur | Fungsi |
| --- | --- |
| Hash table (separate chaining, resize saat load factor > 0.75) | memetakan full path ke node |
| BST (satu per folder) | menyimpan isi folder, urut nama ascending |
| B-tree (order dapat dikonfigurasi) | indeks global ukuran file, key `(size, node_id)` |
| Directed graph | edge containment dan edge symlink |

Tidak ada `dict`, `set`, `heapq`, `bisect`, atau library tree/graph yang
dipakai sebagai struktur data inti. Hanya `list` biasa.

## Cara menjalankan

Butuh Python 3.10 atau lebih baru. Tidak ada dependensi eksternal.

```bash
cd dsa-final-project
python main.py
```

Prompt menampilkan folder aktif, misalnya `vfs:/docs$`.

Pilih order B-tree saat mulai:

```bash
python main.py --order 16
```

Mode non-interaktif (input dari pipe) juga bekerja:

```bash
printf 'mkdir docs\ncd docs\ntouch a.txt --size 10\nls\nexit\n' | python main.py
```

## Daftar command

| Command | Perilaku |
| --- | --- |
| `mkdir <name>` | buat folder di folder aktif; nama duplikat ditolak |
| `touch <name> --size <n>` | buat file dengan ukuran `n` byte; nama duplikat ditolak |
| `cd <path>` | pindah folder; menerima path absolut, relatif, `..`, dan `/` |
| `ls` | tampilkan isi folder aktif, urut nama ascending |
| `stat <path>` | lookup path lewat hash table |
| `ln <target> <name>` | buat symlink `name` menuju `target` |
| `tree [--follow-links]` | tampilkan pohon; `--follow-links` mengikuti symlink tanpa infinite loop |
| `find --size <min>..<max>` | cari file dengan ukuran dalam rentang inklusif |
| `find --size <min> <max>` | bentuk yang sama dengan dua argumen |
| `rm <name>` | hapus file, symlink, atau folder kosong |
| `help` | tampilkan bantuan |
| `exit` / `quit` | keluar |

Contoh sesi:

```
vfs:/$ mkdir docs
created folder /docs
vfs:/$ cd docs
/docs
vfs:/docs$ touch notes.txt --size 120
created file /docs/notes.txt (120 B)
vfs:/docs$ touch report.pdf --size 2048
created file /docs/report.pdf (2048 B)
vfs:/docs$ ln notes.txt shortcut
created symlink /docs/shortcut -> /docs/notes.txt
vfs:/docs$ ls
notes.txt (120 B)
report.pdf (2048 B)
shortcut -> /docs/notes.txt
vfs:/docs$ find --size 100..200
120 B	/docs/notes.txt
vfs:/docs$ tree --follow-links
notes.txt (120 B)
report.pdf (2048 B)
shortcut -> /docs/notes.txt (120 B)
vfs:/docs$ cd /
vfs:/$ tree --follow-links
docs/
  notes.txt (120 B)
  report.pdf (2048 B)
  shortcut -> /docs/notes.txt (120 B)
vfs:/$ rm /docs/notes.txt
removed /docs/notes.txt
vfs:/$ tree
docs/
  report.pdf (2048 B)
  shortcut -> /docs/notes.txt [broken]
```

## Perilaku edge case

| Kasus | Perilaku |
| --- | --- |
| Nama duplikat (`mkdir`, `touch`, `ln`) | ditolak: `error: already exists: <name>` |
| Path tidak ada | `error: path not found: <path>` |
| `cd` ke file | `error: not a directory: <path>` |
| `rm` folder tidak kosong | ditolak: `error: directory not empty: <path> ...`. Hapus isinya dulu |
| `rm` folder kosong | diizinkan |
| `rm /` atau folder aktif | ditolak |
| `ln` ke target tidak ada | ditolak: `error: path not found: <target>` |
| Symlink cycle | `tree --follow-links` menampilkan `[cycle]` lalu berhenti |
| Symlink ke symlink | diikuti sampai node akhir |
| `rm` target yang masih dirujuk link | link tetap ada dan ditampilkan `[broken]` |
| `--size` negatif atau bukan angka | ditolak dengan pesan jelas |
| `find` dengan min > max | ditolak: `minimum size is greater than maximum size` |
| B-tree kosong | `find` mengembalikan `no files in range` |
| Ukuran file sama | diurutkan menurut `node_id` (tie-break key B-tree) |
| Order B-tree < 3 | ditolak saat start (`--order` divalidasi) |

Semua kesalahan ditampilkan sebagai `error: ...`. Program tidak crash dan
tetap menerima command berikutnya.

## Menjalankan test

```bash
cd dsa-final-project
python -m unittest discover -s tests -t . -v
```

Hasil saat ini: 62 test, semuanya lolos (hash table, BST, B-tree order 3,
16, 128, graph, dan integrasi). Test integrasi memanggil
`Explorer.validate()` setelah **setiap** command untuk memastikan hash
table, BST per folder, B-tree, dan graph tetap konsisten.

## Menjalankan eksperimen

```bash
cd dsa-final-project
python experiments/run_experiments.py
```

Script mencetak tinggi BST dan jumlah node yang dikunjungi untuk input
terurut dan acak, lalu jumlah node yang dikunjungi saat `find` pada B-tree
order 3, 16, dan 128. Semua counter berasal dari dalam struktur data.
Output nyata dan pembahasannya ada di `REPORT_NOTES.md`.

## Struktur folder

```
dsa-final-project/
  README.md
  main.py
  explorer/
    __init__.py
    nodes.py       model node (folder, file, link)
    hash_table.py  path -> node
    bst.py         satu BST per folder
    btree.py       indeks ukuran file
    graph.py       containment dan symlink
    filesystem.py  satu-satunya tempat mutasi keempat indeks
    commands.py    parser dan formatter CLI
  tests/
    test_hash_table.py
    test_bst.py
    test_btree.py
    test_graph.py
    test_integration.py
  experiments/
    run_experiments.py
  REPORT_NOTES.md
```

## Batasan

- Hanya di memori; data hilang saat program keluar. Tidak ada penyimpanan.
- Tidak ada `rename`, `cp`, `mv`, atau `rm -r`.
- `mkdir` dan `touch` hanya menerima nama entri, bukan path bertingkat.
- B-tree memakai lazy deletion sehingga key terhapus tetap memakan ruang.
- Symlink tidak diikuti oleh `cd`, `ls`, dan `stat`; hanya `tree
  --follow-links` yang mengikutinya.
- Order B-tree dipilih saat program mulai dan tetap untuk seluruh sesi.
