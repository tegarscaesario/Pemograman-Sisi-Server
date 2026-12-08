# Dokumentasi REST API Simple LMS (Minggu 6)

Base URL: `http://localhost:8000/api` — Swagger UI: `http://localhost:8000/api/docs`

Semua request/response berformat JSON. API belum memakai autentikasi (dibahas pada Modul 7).
Error dikembalikan dalam bentuk `{"detail": "pesan kesalahan"}`.

## 1. Ringkasan Endpoint

| Method | URL | Fungsi | Status sukses |
|---|---|---|---|
| GET | /api/hello | Tes API | 200 |
| GET | /api/courses?limit=20 | Daftar Course (maks 100) | 200 |
| GET | /api/courses/{id} | Detail Course | 200 |
| GET | /api/courses/{id}/lessons | Daftar Lesson sebuah Course | 200 |
| POST | /api/courses | Tambah Course | 201 |
| PUT | /api/courses/{id} | Ganti seluruh data Course | 200 |
| PATCH | /api/courses/{id} | Ubah sebagian data Course | 200 |
| DELETE | /api/courses/{id} | Hapus Course | 204 |
| GET | /api/lessons?limit=20&offset=0&course_id= | Daftar Lesson | 200 |
| GET | /api/lessons/{id} | Detail Lesson | 200 |
| POST | /api/lessons | Tambah Lesson | 201 |
| PUT | /api/lessons/{id} | Ganti seluruh data Lesson | 200 |
| PATCH | /api/lessons/{id} | Ubah sebagian data Lesson | 200 |
| DELETE | /api/lessons/{id} | Hapus Lesson | 204 |
| GET | /api/enrollments?limit=20&offset=0&course_id=&student_id= | Daftar Enrollment | 200 |
| POST | /api/enrollments | Daftarkan mahasiswa ke Course | 201 |
| DELETE | /api/enrollments/{id} | Hapus pendaftaran | 204 |

## 2. CRUD Lesson (Tugas Wajib 1)

### GET /api/lessons
Query: `limit` (default 20, otomatis dibatasi 1–100), `offset` (default 0), `course_id` (opsional, filter).

Response 200:
```json
[
  {"id": 1, "course_id": 3, "course_code": "DM01", "title": "Pengenalan Data Mining", "content": "Isi materi", "order": 1}
]
```

### GET /api/lessons/{id}
Response 200: satu objek Lesson (bentuk sama seperti di atas). Response 404 bila ID tidak ada.

### POST /api/lessons
Request:
```json
{"course_id": 3, "title": "Data Preprocessing", "content": "Isi materi", "order": 2}
```
Response 201:
```json
{"id": 2, "course_id": 3, "course_code": "DM01", "title": "Data Preprocessing", "content": "Isi materi", "order": 2}
```
Error:

| Status | Penyebab |
|---|---|
| 404 | Course tidak ditemukan |
| 400 | Judul kosong, order < 1, atau order sudah dipakai Lesson lain pada Course yang sama |

### PUT /api/lessons/{id}
Semua field wajib dikirim.
```json
{"course_id": 3, "title": "Data Preprocessing (Revisi)", "content": "Isi baru", "order": 2}
```
Response 200: objek Lesson terbaru. Error: 404 (Lesson/Course tidak ada), 400 (judul kosong / order tidak valid / order bentrok).

### PATCH /api/lessons/{id}
Cukup kirim field yang diubah, contoh:
```json
{"title": "Judul baru"}
```
Response 200: objek Lesson terbaru. Body kosong → 400. Jika `course_id` atau `order` diubah, keunikan order tetap diperiksa terhadap Course tujuan.

### DELETE /api/lessons/{id}
Response 204 (tanpa body). 404 bila tidak ditemukan.

## 3. API Enrollment (Tugas Wajib 2)

### GET /api/enrollments
Query: `limit`, `offset`, `course_id`, `student_id` (opsional).

Response 200:
```json
[
  {"id": 1, "student_id": 5, "student_username": "mhs01", "course_id": 3, "course_code": "DM01", "enrolled_at": "2026-11-20T08:30:00+00:00"}
]
```

### POST /api/enrollments
Request:
```json
{"student_id": 5, "course_id": 3}
```
Response 201: objek Enrollment (bentuk seperti di atas).

| Status | Penyebab |
|---|---|
| 400 | User tidak ada atau role bukan STUDENT |
| 404 | Course tidak ditemukan |
| 400 | Course tidak aktif (`is_active = false`) |
| 400 | Mahasiswa sudah terdaftar pada Course yang sama |

### DELETE /api/enrollments/{id}
Response 204. 404 bila tidak ditemukan.

## 4. CRUD Course (Guided Lab)

Response `CourseOut`:
```json
{"id": 1, "code": "API001", "title": "Praktikum REST API", "is_active": true, "lecturer_username": "api_lecturer"}
```
- POST `/api/courses` body: `{"code": "API001", "title": "Praktikum REST API", "lecturer_id": 2, "description": "..."}` → 201; 400 bila kode/judul kosong, lecturer tidak valid, atau kode sudah dipakai.
- PUT `/api/courses/{id}` body: `code, title, lecturer_id, description, is_active` (semua wajib) → 200.
- PATCH `/api/courses/{id}` body: field yang diubah saja → 200.
- DELETE `/api/courses/{id}` → 204. Perhatian: Lesson, Assignment, dan Enrollment terkait ikut terhapus (CASCADE).

## 5. Penggunaan select_related() dan prefetch_related()

| Endpoint | Optimasi | Alasan |
|---|---|---|
| GET /api/courses, /api/courses/{id} | `select_related("lecturer")` | `lecturer_username` berasal dari relasi ForeignKey. Dengan JOIN, dosen ikut diambil dalam 1 query, sehingga tidak terjadi N+1 query. |
| GET /api/courses/{id}/lessons | `prefetch_related("lessons")` | Satu Course punya banyak Lesson (one-to-many). Seluruh Lesson diambil dengan 1 query tambahan. |
| GET/POST/PUT/PATCH /api/lessons | `select_related("course")` | `course_code` pada setiap Lesson diambil lewat JOIN. |
| GET /api/enrollments | `select_related("student", "course")` | `student_username` dan `course_code` diambil sekaligus lewat JOIN. |

Pembuktian: test `test_list_lessons_uses_constant_queries` dan `test_list_enrollments_uses_constant_queries` memakai `assertNumQueries(1)` — jumlah query tetap 1 berapa pun jumlah datanya.

Pembatasan data: seluruh endpoint GET list memakai `limit` (maksimal 100) agar dataset 10.000 Course tidak terkirim sekaligus.

## 6. Hasil Automated Testing

```
docker compose exec app python manage.py check
docker compose exec app python manage.py test catalog
```
Total 41 test (3 test lama + 38 test API), seluruhnya lulus (`OK`). Test wajib tugas:

| No | Test | Method |
|---|---|---|
| 1 | Berhasil menambahkan Lesson | `LessonAPITest.test_create_lesson_success` |
| 2 | Berhasil memperbarui Lesson (PUT dan PATCH) | `test_update_lesson_put_success`, `test_update_lesson_patch_success` |
| 3 | Berhasil menghapus Lesson | `test_delete_lesson_success` |
| 4 | Gagal menambah Lesson, Course tidak ditemukan | `test_create_lesson_course_not_found` |
| 5 | Berhasil mendaftarkan mahasiswa | `EnrollmentAPITest.test_enroll_student_success` |
| 6 | Gagal mendaftar dua kali | `test_enroll_student_twice_fails` |
