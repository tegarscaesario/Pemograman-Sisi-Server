# Laporan Pengujian Keamanan Modul 8 — Simple LMS

Pengujian: Enrollment, Lesson, Assignment, Submission (JWT + RBAC + ownership + membership + field-level).

**Cara menghasilkan "Aktual":** kolom Aktual di bawah berasal dari automated test
`catalog/test_security_modul8.py` (`docker compose exec app python manage.py test`).
Sebelum dikumpulkan, jalankan ulang skenario ini lewat Swagger (`/api/docs`), tempel screenshot
(sembunyikan token dan password), dan ubah kolom Aktual bila hasil di Swagger berbeda.

Akun uji: ADMIN, dosen A (pemilik Course A), dosen B (pemilik Course B), mahasiswa S1 dan S3
(peserta Course A), mahasiswa S2 (bukan peserta Course A).

## LAB A — Enrollment

| ID | Endpoint / role | Harapan | Aktual | PASS/FAIL | Test |
|---|---|---|---|---|---|
| A01 | POST /enrollments / STUDENT daftar diri sendiri | 201 | 201 | PASS | test_a01_student_enroll_self |
| A02 | POST /enrollments / STUDENT atas nama mahasiswa lain | 403 | 403 | PASS | test_a02_student_enroll_other |
| A03 | POST /enrollments / ulangi A01 | 409 | 409 | PASS | test_a03_duplicate_enrollment_409 |
| A04 | GET /enrollments / STUDENT hanya milik sendiri | 200 | 200 (hanya miliknya) | PASS | test_a04_student_list_only_own |
| A05 | GET /enrollments/{id} / LECTURER Course lain | 403 | 403 | PASS | test_a05_lecturer_detail_other_course |
| A06 | DELETE /enrollments/{id} / STUDENT | 403 | 403 | PASS | test_a06_student_delete_enrollment |
| A07 | DELETE /enrollments/{id} / ADMIN | 204 | 204 | PASS | test_a07_admin_delete_enrollment |

## LAB B — Lesson

| ID | Endpoint / role | Harapan | Aktual | PASS/FAIL | Test |
|---|---|---|---|---|---|
| B01 | GET /lessons/{id} / STUDENT peserta | 200 | 200 | PASS | test_b01_member_student_get_lesson |
| B02 | GET /lessons/{id} / STUDENT bukan peserta | 403 | 403 | PASS | test_b02_non_member_get_lesson |
| B03 | POST /lessons / STUDENT | 403 | 403 | PASS | test_b03_student_post_lesson |
| B04 | POST /lessons / LECTURER pemilik | 201 | 201 | PASS | test_b04_owner_post_lesson |
| B05 | PATCH /lessons/{id} / LECTURER lain | 403 | 403 | PASS | test_b05_other_lecturer_patch |
| B06 | PATCH course_id ke Course dosen lain / pemilik | 403 | 403 | PASS | test_b06_owner_move_lesson_to_other_lecturer_course |
| B07 | DELETE /lessons/{id} / ADMIN | 204 | 204 | PASS | test_b07_admin_delete_lesson |

## LAB C — Assignment

| ID | Endpoint / role | Harapan | Aktual | PASS/FAIL | Test |
|---|---|---|---|---|---|
| C01 | GET /assignments/{id} / STUDENT peserta | 200 | 200 | PASS | test_c01_member_student_get_assignment |
| C02 | GET /assignments/{id} / STUDENT bukan peserta | 403 | 403 | PASS | test_c02_non_member_get_assignment |
| C03 | POST /assignments / STUDENT | 403 | 403 | PASS | test_c03_student_post_assignment |
| C04 | POST /assignments / LECTURER pemilik | 201 | 201 | PASS | test_c04_owner_post_assignment |
| C05 | PATCH /assignments/{id} / LECTURER lain | 403 | 403 | PASS | test_c05_other_lecturer_patch |
| C06 | PATCH pindah Assignment berisi Submission / pemilik | 409 | 409 | PASS | test_c06_move_assignment_with_submission_409 |
| C07 | DELETE /assignments/{id} tanpa Submission / ADMIN | 204 | 204 | PASS | test_c07_admin_delete_assignment_without_submission |

## LAB D — Submission

| ID | Endpoint / role | Harapan | Aktual | PASS/FAIL | Test |
|---|---|---|---|---|---|
| D01 | POST /submissions / STUDENT peserta, tanpa grade | 201 | 201 | PASS | test_d01_member_student_post_own_without_grade |
| D02 | POST /submissions / STUDENT dengan grade: 0 | 403 | 403 | PASS | test_d02_student_post_with_grade_zero |
| D03 | POST /submissions / STUDENT atas nama orang lain | 403 | 403 | PASS | test_d03_student_post_for_other_student |
| D04 | POST /submissions / STUDENT bukan peserta | 403 | 403 | PASS | test_d04_non_member_student_post |
| D05 | GET /submissions/{id} / STUDENT milik orang lain | 403 | 403 | PASS | test_d05_student_get_other_submission |
| D06 | PATCH content sendiri sebelum dinilai / STUDENT | 200 | 200 | PASS | test_d06_student_patch_own_content_before_grade |
| D07 | PATCH grade / LECTURER pengampu | 200 | 200 | PASS | test_d07_owner_lecturer_patch_grade |
| D08 | PATCH content / LECTURER pengampu | 403 | 403 | PASS | test_d08_owner_lecturer_patch_content |
| D09 | PATCH grade / LECTURER lain | 403 | 403 | PASS | test_d09_other_lecturer_patch_grade |
| D10 | PATCH/PUT setelah dinilai / STUDENT | 403 | 403 | PASS | test_d10_student_revise_after_graded |
| D11 | DELETE /submissions/{id} / STUDENT | 403 | 403 | PASS | test_d11_student_delete_submission |
| D12 | DELETE /submissions/{id} / ADMIN | 204 | 204 | PASS | test_d12_admin_delete_submission |
| D13 | PATCH grade 101 / LECTURER pengampu | 400 | 400 | PASS | test_d13_grade_out_of_range_400 |
| D14 | GET /submissions tanpa token | 401 | 401 | PASS | test_d14_submission_without_token_401 |

Total 35 skenario modul (di atas minimal 12), seluruhnya PASS pada automated test. Suite lengkap: 150 test, OK.

## Checklist

- [x] JWT pada empat fitur (Enrollment, Lesson, Assignment, Submission) dan `/courses/{id}/lessons`
- [x] Filter daftar berdasarkan hak akses dilakukan sebelum `limit` (`test_limit_applies_after_permission_filter`)
- [x] Course asal dan tujuan diperiksa saat memindahkan Lesson dan Assignment
- [x] Grade hanya oleh dosen pengampu atau ADMIN; mahasiswa tidak dapat mengirim grade (termasuk 0 dan null)
- [x] Mahasiswa tidak dapat merevisi setelah dinilai (termasuk nilai 0)
- [x] `manage.py check` dan seluruh test lulus

## Batasan praktikum

Deadline belum menjadi batas waktu pengiriman; Submission belum punya constraint unik per mahasiswa
dan Assignment; belum ada pengujian konkurensi (revisi vs penilaian bersamaan); Django Admin diamankan
terpisah dari API. Untuk produksi: HTTPS, pengelolaan secret, dan pencabutan token.
