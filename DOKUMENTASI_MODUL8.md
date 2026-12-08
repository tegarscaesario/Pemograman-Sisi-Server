# Dokumentasi Modul 8 — Authorization & Security (Simple LMS)

Semua endpoint di bawah wajib header `Authorization: Bearer <access_token>` (tanpa token → 401).
GET daftar/detail Course dan `/hello` tetap publik.

## Peta hak akses

| Fitur | ADMIN | LECTURER | STUDENT |
|---|---|---|---|
| Enrollment | Semua CRUD | Baca peserta Course sendiri | Daftar dan baca milik sendiri |
| Lesson | Semua CRUD | CRUD Course sendiri | Baca Course yang diikuti |
| Assignment | Semua CRUD | CRUD Course sendiri | Baca Course yang diikuti |
| Submission | Semua CRUD | Baca dan PATCH nilai (grade) Course sendiri | Kirim, baca milik sendiri, revisi sebelum dinilai |

DELETE Submission hanya ADMIN. Daftar (GET list) difilter menurut hak akses sebelum `limit` diterapkan.

## Endpoint

| Method | URL | Status sukses | Status penolakan penting |
|---|---|---|---|
| GET | /api/enrollments | 200 | 401 |
| GET | /api/enrollments/{id} | 200 | 403, 404 |
| POST | /api/enrollments | 201 | 403 (orang lain / LECTURER), 409 (ganda), 400 |
| PUT, PATCH | /api/enrollments/{id} | 200 | 403 (bukan ADMIN), 409 |
| DELETE | /api/enrollments/{id} | 204 | 403 (bukan ADMIN) |
| GET | /api/lessons, /api/lessons/{id} | 200 | 403 (bukan peserta/pemilik) |
| POST, PUT, PATCH, DELETE | /api/lessons[/{id}] | 201 / 200 / 200 / 204 | 403, 400 (order bentrok) |
| GET | /api/courses/{id}/lessons | 200 | 403, 401 |
| GET | /api/assignments, /api/assignments/{id} | 200 | 403 |
| POST, PUT, PATCH, DELETE | /api/assignments[/{id}] | 201 / 200 / 200 / 204 | 403, 409 (berisi Submission, dipindah Course) |
| GET | /api/submissions, /api/submissions/{id} | 200 | 403 |
| POST | /api/submissions | 201 | 403, 400 |
| PUT | /api/submissions/{id} | 200 | 403 (hanya ADMIN dan STUDENT) |
| PATCH | /api/submissions/{id} | 200 | 403, 400 (nilai di luar 0–100) |
| DELETE | /api/submissions/{id} | 204 | 403 (hanya ADMIN) |

## Contoh request

Daftar Course: `POST /api/enrollments` `{"student_id": 7, "course_id": 1}`

Kirim jawaban (STUDENT): `POST /api/submissions` `{"assignment_id": 2, "student_id": 7, "content": "Jawaban Tugas-2"}`
(jangan sertakan `grade`, termasuk 0 atau null → 403).

Revisi sebelum dinilai: `PATCH /api/submissions/{id}` `{"content": "Jawaban revisi"}`

Beri nilai (dosen pengampu): `PATCH /api/submissions/{id}` `{"grade": 90}` (0–100, maksimal 2 desimal).

## Optimasi query

`select_related("student", "course")` pada Enrollment, `select_related("course")` pada Lesson dan
Assignment, `select_related("assignment__course", "student")` pada Submission, dan
`prefetch_related("lessons")` pada `/courses/{id}/lessons`. Test `assertNumQueries(2)` membuktikan
jumlah query tetap (1 autentikasi + 1 data) berapa pun jumlah baris.
