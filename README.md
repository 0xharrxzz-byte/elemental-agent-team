# Elemental Agent Team (`Gemini 4 Neon -> Hidrogen -> Karbon`)

Proyek ini menyediakan **2 cara** untuk menjalankan tim agen software engineering 3 lapis (**Gemini 4 Neon → Hidrogen → Karbon**) yang nyaman diakses dari **HP maupun Antigravity Web**:

1. **Langsung di Antigravity Web / HP (Native Skill + `run_workflow` + `/teamwork`)** — tanpa perlu server atau API key tambahan.
2. **Web App Mobile-First Mandiri (`app.py`)** — dashboard responsif bergaya mobile/PWA yang memanggil API `gemini-4-neon`, `gemini-4-hydrogen` (paralel), dan `gemini-4-carbon` dengan progres real-time (SSE).

---

## Arsitektur 3 Lapis

```text
[Tugas Coding]
      │
      ▼
1. Gemini 4 Neon (Planner & Architect)
   └─ Menganalisis konteks, kontrak API, dan memecah tugas menjadi slice paralel
      │
      ▼
2. Gemini 4 Hidrogen × N (Parallel Workers)
   └─ Mengeksekusi subtugas + unit test secara bersamaan (cepat & hemat)
      │
      ▼
3. Gemini 4 Karbon (Deep Reviewer & Auditor)
   └─ Audit mendalam: bug, edge case, keamanan, & verifikasi kualitas
      └─ Jika NEEDS_FIX -> kirim perbaikan ke Hidrogen -> audit ulang Karbon
```

---

## Cara 1: Pakai Langsung di Antigravity Web / HP (Direkomendasikan)

Skill `elemental-agent-team` sudah tersedia di repo ini (`.agents/skills/elemental-agent-team/`) dan diinstal secara global (`~/.agents/skills/elemental-agent-team/`).

### A. Mode Otomatis (`run_workflow`)
1. Pastikan model chat di Antigravity diatur ke **Gemini 4 Neon**.
2. Dari HP atau Antigravity Web, cukup kirim pesan seperti:
   > *"Jalankan tim agen Neon -> Hidrogen -> Karbon untuk membuat REST API autentikasi JWT + unit test."*
3. Antigravity akan otomatis menjalankan `team_workflow.py` (Neon merencanakan → Hidrogen mengeksekusi paralel → Test verification → Karbon mengaudit & memverifikasi perbaikan) dan menampilkan ringkasan singkat yang nyaman dibaca di HP.

### B. Mode Interaktif (`/teamwork`)
Jika ingin memantau agen secara live di papan Swarm, ketik `/teamwork` dan gunakan template di [teamwork-playbook.md](./.agents/skills/elemental-agent-team/references/teamwork-playbook.md).

---

## Cara 2: Jalankan Web App Mobile Mandiri

Tanpa instalasi dependensi pihak ketiga (cukup Python 3.10+):

```bash
export GEMINI_API_KEY="YOUR_API_KEY"   # Opsional: bisa juga pakai Mode Demo
python3 app.py
```

Buka di browser HP / komputer: `http://localhost:8080` (atau gunakan IP LAN / deploy ke Cloud Run untuk akses publik dari HP).

### Menjalankan Unit Test

```bash
python3 -m unittest discover -s tests -v
```
