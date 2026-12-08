# Playbook `/teamwork` — Tim Agen Gemini 4 Neon -> Hidrogen -> Karbon

Gunakan playbook ini jika Anda mengakses Antigravity dari **HP / Antigravity Web**
dan ingin menjalankan tim agen secara **interaktif** di papan Swarm (`/teamwork`)
dengan nama model eksplisit pada masing-masing anggota tim.

## Template Prompt Cepat (Copy-Paste di HP)

Ketik `/teamwork` lalu tempel prompt berikut dan ganti bagian `[TUGAS ANDA]`:

```text
/teamwork Bangun/kerjakan tugas berikut menggunakan arsitektur 3 lapis Gemini 4:

1. **neon-lead** (model: Gemini 4 Neon, workspace: inherit):
   - Analisis codebase, buat rencana arsitektur, kontrak API/tipe data, dan pecah tugas menjadi file slice yang TIDAK tumpang tindih.
2. **hydrogen-dev** (n: 2 atau 3 sesuai jumlah slice, model: Gemini 4 Hydrogen, workspace: share):
   - Eksekusi paralel setiap slice kode + unit test secara cepat sesuai kontrak dari neon-lead.
3. **carbon-auditor** (model: Gemini 4 Carbon, workspace: inherit):
   - Review mendalam semua perubahan, cek bug/edge case/keamanan, jalankan test suite, dan minta perbaikan ke hydrogen-dev sampai benar-benar bersih & lulus test.

Tugas: [TUGAS ANDA]
```

## Pembagian Peran & Biaya

| Peran | Model | Workspace | Fokus Utama |
| :--- | :--- | :--- | :--- |
| Coordinator / Planner | **Gemini 4 Neon** | `inherit` | Dekomposisi tugas, kontrak antar-modul, integrasi hasil |
| Parallel Workers | **Gemini 4 Hydrogen** | `share` | Penulisan kode paralel, unit test, perbaikan cepat |
| Deep Reviewer / Auditor | **Gemini 4 Carbon** | `inherit` | Audit logika, arsitektur, keamanan, edge cases, verifikasi akhir |

## Kapan Pilih Mode Mana?

- **Mode Skill / `run_workflow` (Otomatis)**: Paling praktis di HP — cukup ketik:
  > *"Jalankan tim agen Neon -> Hidrogen -> Karbon untuk membangun [fitur X]"*
  Pipeline berjalan otomatis dari perencanaan sampai audit akhir dan menghasilkan ringkasan singkat yang nyaman dibaca di layar HP.
- **Mode `/teamwork` (Interaktif)**: Cocok untuk proyek besar yang butuh koordinasi real-time di mana Anda ingin memantau atau menyela worker di tengah jalan.
