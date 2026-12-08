# Dokumentasi Modul 7 — Authentication, JWT, RBAC & Course Ownership

## 1. Konfigurasi
Tambahkan ke `.env` (contoh ada di `.env.example`; `.env` sudah ada di `.gitignore`):
```
JWT_SECRET=<secret-acak-minimal-32-karakter>
JWT_ACCESS_MINUTES=30
```
Dependency baru: `PyJWT>=2.9,<3`, `python-dotenv>=1.0,<2`. Setelah itu: `docker compose up -d --build app`.

## 2. Endpoint Authentication

| Method | URL | Fungsi | Status |
|---|---|---|---|
| POST | /api/auth/login | Login, mendapat JWT | 200 / 401 |
| GET | /api/auth/me | Identitas user dari token (Bearer) | 200 / 401 |

Request login: `{"username": "lec_a", "password": "test12345"}`
Response 200: `{"access_token": "<jwt>", "token_type": "bearer"}`
Response 401: `{"detail": "Invalid credentials"}`
Response /me: `{"id": 2, "username": "lec_a", "role": "LECTURER"}`

## 3. Hak akses Course

| Tindakan | ADMIN | LECTURER | STUDENT |
|---|---|---|---|
| Membuat Course | Ya | Ya (hanya atas namanya) | Tidak (403) |
| Mengubah Course sendiri | Ya | Ya | Tidak (403) |
| Mengubah Course dosen lain | Ya | Tidak (403) | Tidak (403) |
| Menghapus Course sendiri | Ya | Ya | Tidak (403) |
| Menghapus Course dosen lain | Ya | Tidak (403) | Tidak (403) |
| Memindahkan kepemilikan Course | Ya | Tidak (403) | Tidak (403) |

GET Course tetap publik. Endpoint Lesson dan Enrollment belum diamankan (Modul 8).
Tanpa token atau token tidak valid/kedaluwarsa → 401. Course tidak ada (dengan token berizin) → 404.

## 4. Hasil skenario pengujian (otomatis)

| ID | Skenario | Harapan | Test |
|---|---|---|---|
| M7-01 | Login benar | 200 + token | test_m7_01_login_success |
| M7-02 | Login password salah | 401 | test_m7_02_login_wrong_password |
| M7-03 | /me token valid | 200 | test_m7_03_me_valid_token |
| M7-04 | /me tanpa token | 401 | test_m7_04_me_no_token |
| M7-05 | /me token diubah | 401 | test_m7_05_me_tampered_token |
| M7-06 | /me token kedaluwarsa | 401 | test_m7_06_me_expired_token |
| M7-07 | STUDENT POST /courses | 403 | test_m7_07_student_cannot_create_course |
| M7-08 | Dosen A buat Course sendiri | 201 | test_m7_08_lecturer_creates_own_course |
| M7-09 | Dosen A buat atas nama B | 403 | test_m7_09_lecturer_creates_for_other_lecturer |
| M7-10 | Dosen A PUT/PATCH Course A | 200 | test_m7_10_owner_put_and_patch |
| M7-11 | Dosen B PUT/PATCH Course A | 403 | test_m7_11_other_lecturer_cannot_put_or_patch |
| M7-12 | Dosen A ubah pemilik ke B | 403 | test_m7_12_lecturer_cannot_transfer_ownership |
| M7-13 | ADMIN PUT/PATCH Course A | 200 | test_m7_13_admin_can_put_and_patch |
| M7-14 | STUDENT DELETE | 403 | test_m7_14_student_cannot_delete_course |
| M7-15 | Course tidak ada | 404 | test_m7_15_course_not_found_with_permitted_token |
| M7-16 | ADMIN buat Course | 201 | test_m7_16_admin_can_create_course |
| M7-17 | Dosen A hapus Course sendiri | 204 | test_m7_17_owner_deletes_own_course |
| M7-18 | Dosen B hapus Course A | 403 | test_m7_18_other_lecturer_cannot_delete |
| M7-19 | ADMIN hapus Course dosen | 204 | test_m7_19_admin_deletes_lecturer_course |
| M7-20 | POST tanpa token | 401 | test_m7_20_post_course_without_token |
| M7-21 | PUT/PATCH/DELETE tanpa token | 401 | test_m7_21_write_course_without_token |

Perintah: `docker compose exec app python manage.py test` — 69 test (41 dari Modul 6, 28 baru Modul 7), seluruhnya OK.
Pengujian manual via Swagger (`/api/docs`, tombol Authorize) tetap perlu dijalankan dan di-screenshot (sembunyikan password dan JWT).
