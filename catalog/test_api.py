"""
Automated test REST API Simple LMS (Minggu 6).

Jalankan:
    docker compose exec app python manage.py test catalog
"""
from django.test import TestCase

from catalog.models import Course, Enrollment, Lesson
from users.models import User
from users.security import create_access_token


class CourseAPITest(TestCase):
    """Test dari Guided Lab (GET, PUT, PATCH, DELETE) + POST Course."""

    def setUp(self):
        self.lecturer = User.objects.create_user(
            username="api_lecturer", password="test12345", role="LECTURER"
        )
        self.course = Course.objects.create(
            code="API_TEST", title="Course API Test", lecturer=self.lecturer
        )
        # JWT dosen pemilik Course (Modul 7)
        self.token = create_access_token(self.lecturer)
        self.auth_header = f"Bearer {self.token}"

    def test_hello(self):
        response = self.client.get("/api/hello")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["message"], "Selamat datang di Simple LMS API"
        )

    def test_list_courses(self):
        response = self.client.get("/api/courses?limit=5")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any(row["code"] == "API_TEST" for row in response.json()))

    def test_detail_course(self):
        response = self.client.get(f"/api/courses/{self.course.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["code"], "API_TEST")

    def test_course_not_found(self):
        response = self.client.get("/api/courses/99999999")
        self.assertEqual(response.status_code, 404)

    def test_course_lessons(self):
        Lesson.objects.create(course=self.course, title="L1", content="x", order=1)
        # Modul 8: endpoint ini wajib JWT (dosen pemilik / peserta / ADMIN)
        response = self.client.get(
            f"/api/courses/{self.course.id}/lessons",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["course_code"], "API_TEST")
        self.assertEqual(len(body["lessons"]), 1)

    def test_post_course(self):
        response = self.client.post(
            "/api/courses",
            data={
                "code": "API001",
                "title": "Praktikum REST API",
                "lecturer_id": self.lecturer.id,
                "description": "Course dibuat melalui API",
            },
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["code"], "API001")
        self.assertTrue(Course.objects.filter(code="API001").exists())

    def test_post_course_duplicate_code(self):
        response = self.client.post(
            "/api/courses",
            data={
                "code": "API_TEST",
                "title": "Duplikat",
                "lecturer_id": self.lecturer.id,
            },
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 400)

    def test_post_course_invalid_lecturer(self):
        student = User.objects.create_user(
            username="stud_x", password="test12345", role="STUDENT"
        )
        admin = User.objects.create_user(
            username="adm_x", password="test12345", role="ADMIN"
        )
        response = self.client.post(
            "/api/courses",
            data={"code": "API002", "title": "X", "lecturer_id": student.id},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {create_access_token(admin)}",
        )
        self.assertEqual(response.status_code, 400)

    def test_put_course(self):
        response = self.client.put(
            f"/api/courses/{self.course.id}",
            data={
                "code": "API_UPDATED",
                "title": "Course Diperbarui",
                "lecturer_id": self.lecturer.id,
                "description": "Update dengan PUT",
                "is_active": True,
            },
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 200)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Course Diperbarui")

    def test_patch_course(self):
        response = self.client.patch(
            f"/api/courses/{self.course.id}",
            data={"title": "Judul Baru"},
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 200)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Judul Baru")
        self.assertEqual(self.course.code, "API_TEST")

    def test_patch_course_empty_body(self):
        response = self.client.patch(
            f"/api/courses/{self.course.id}",
            data={},
            content_type="application/json",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 400)

    def test_delete_course(self):
        response = self.client.delete(
            f"/api/courses/{self.course.id}",
            HTTP_AUTHORIZATION=self.auth_header,
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Course.objects.filter(id=self.course.id).exists())


class LessonAPITest(TestCase):
    """Test CRUD Lesson (Tugas Wajib 1)."""

    def setUp(self):
        self.lecturer = User.objects.create_user(
            username="lec_lesson", password="test12345", role="LECTURER"
        )
        self.course = Course.objects.create(
            code="LSN01", title="Course Lesson", lecturer=self.lecturer
        )
        self.other_course = Course.objects.create(
            code="LSN02", title="Course Lain", lecturer=self.lecturer
        )
        self.lesson = Lesson.objects.create(
            course=self.course, title="Lesson 1", content="Isi 1", order=1
        )
        # Modul 8: endpoint Lesson dilindungi JWT -> uji sebagai ADMIN
        self.admin = User.objects.create_user(
            username="adm_lesson", password="test12345", role="ADMIN"
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            "Bearer " + create_access_token(self.admin)
        )

    def _post(self, **overrides):
        data = {
            "course_id": self.course.id,
            "title": "Lesson Baru",
            "content": "Isi",
            "order": 2,
        }
        data.update(overrides)
        return self.client.post(
            "/api/lessons", data=data, content_type="application/json"
        )

    # --- Test wajib tugas (1-4) ---
    def test_create_lesson_success(self):
        response = self._post()
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["course_code"], "LSN01")
        self.assertEqual(body["order"], 2)
        self.assertTrue(
            Lesson.objects.filter(course=self.course, order=2).exists()
        )

    def test_update_lesson_put_success(self):
        response = self.client.put(
            f"/api/lessons/{self.lesson.id}",
            data={
                "course_id": self.course.id,
                "title": "Lesson 1 Revisi",
                "content": "Isi revisi",
                "order": 5,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Lesson 1 Revisi")
        self.assertEqual(self.lesson.order, 5)

    def test_update_lesson_patch_success(self):
        response = self.client.patch(
            f"/api/lessons/{self.lesson.id}",
            data={"title": "Judul Patch"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Judul Patch")
        self.assertEqual(self.lesson.order, 1)  # tidak berubah

    def test_delete_lesson_success(self):
        response = self.client.delete(f"/api/lessons/{self.lesson.id}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Lesson.objects.filter(id=self.lesson.id).exists())

    def test_create_lesson_course_not_found(self):
        response = self._post(course_id=99999999)
        self.assertEqual(response.status_code, 404)

    # --- Test tambahan ---
    def test_create_lesson_duplicate_order_same_course(self):
        response = self._post(order=1)  # order 1 sudah dipakai
        self.assertEqual(response.status_code, 400)

    def test_create_lesson_same_order_different_course_allowed(self):
        response = self._post(course_id=self.other_course.id, order=1)
        self.assertEqual(response.status_code, 201)

    def test_patch_lesson_duplicate_order(self):
        Lesson.objects.create(course=self.course, title="L2", content="", order=2)
        response = self.client.patch(
            f"/api/lessons/{self.lesson.id}",
            data={"order": 2},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_put_lesson_keep_own_order_allowed(self):
        response = self.client.put(
            f"/api/lessons/{self.lesson.id}",
            data={
                "course_id": self.course.id,
                "title": "Sama order",
                "content": "x",
                "order": 1,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

    def test_patch_lesson_move_course_conflict(self):
        Lesson.objects.create(
            course=self.other_course, title="X", content="", order=1
        )
        response = self.client.patch(
            f"/api/lessons/{self.lesson.id}",
            data={"course_id": self.other_course.id},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_create_lesson_invalid_order(self):
        response = self._post(order=0)
        self.assertEqual(response.status_code, 400)

    def test_list_lessons_with_limit(self):
        for i in range(2, 8):
            Lesson.objects.create(
                course=self.course, title=f"L{i}", content="", order=i
            )
        response = self.client.get("/api/lessons?limit=3")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 3)

    def test_list_lessons_limit_clamped_to_max(self):
        response = self.client.get("/api/lessons?limit=100000")
        self.assertEqual(response.status_code, 200)

    def test_list_lessons_uses_constant_queries(self):
        for i in range(2, 12):
            Lesson.objects.create(
                course=self.course, title=f"L{i}", content="", order=i
            )
        # 1 query autentikasi (user dari JWT) + 1 query Lesson (select_related)
        # berapa pun jumlah Lesson
        with self.assertNumQueries(2):
            self.client.get("/api/lessons?limit=50")

    def test_detail_lesson(self):
        response = self.client.get(f"/api/lessons/{self.lesson.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "Lesson 1")

    def test_detail_lesson_not_found(self):
        response = self.client.get("/api/lessons/99999999")
        self.assertEqual(response.status_code, 404)


class EnrollmentAPITest(TestCase):
    """Test API Enrollment (Tugas Wajib 2)."""

    def setUp(self):
        self.lecturer = User.objects.create_user(
            username="lec_enr", password="test12345", role="LECTURER"
        )
        self.student = User.objects.create_user(
            username="stud_enr", password="test12345", role="STUDENT"
        )
        self.course = Course.objects.create(
            code="ENR01", title="Course Enrollment", lecturer=self.lecturer
        )
        # Modul 8: endpoint Enrollment dilindungi JWT -> uji sebagai ADMIN
        self.admin = User.objects.create_user(
            username="adm_enr", password="test12345", role="ADMIN"
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            "Bearer " + create_access_token(self.admin)
        )

    def _post(self, student_id=None, course_id=None):
        return self.client.post(
            "/api/enrollments",
            data={
                "student_id": student_id or self.student.id,
                "course_id": course_id or self.course.id,
            },
            content_type="application/json",
        )

    # --- Test wajib tugas (5-6) ---
    def test_enroll_student_success(self):
        response = self._post()
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body["student_username"], "stud_enr")
        self.assertEqual(body["course_code"], "ENR01")
        self.assertTrue(
            Enrollment.objects.filter(
                student=self.student, course=self.course
            ).exists()
        )

    def test_enroll_student_twice_fails(self):
        self.assertEqual(self._post().status_code, 201)
        response = self._post()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            Enrollment.objects.filter(
                student=self.student, course=self.course
            ).count(),
            1,
        )

    # --- Test tambahan ---
    def test_enroll_non_student_fails(self):
        response = self._post(student_id=self.lecturer.id)
        self.assertEqual(response.status_code, 400)

    def test_enroll_user_not_found(self):
        response = self._post(student_id=99999999)
        self.assertEqual(response.status_code, 400)

    def test_enroll_course_not_found(self):
        response = self._post(course_id=99999999)
        self.assertEqual(response.status_code, 404)

    def test_enroll_inactive_course_fails(self):
        self.course.is_active = False
        self.course.save()
        response = self._post()
        self.assertEqual(response.status_code, 400)

    def test_list_enrollments(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        response = self.client.get("/api/enrollments?limit=5")
        self.assertEqual(response.status_code, 200)
        rows = response.json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["course_code"], "ENR01")

    def test_list_enrollments_uses_constant_queries(self):
        for i in range(8):
            s = User.objects.create_user(
                username=f"s{i}", password="test12345", role="STUDENT"
            )
            Enrollment.objects.create(student=s, course=self.course)
        # 1 query autentikasi + 1 query Enrollment (select_related)
        with self.assertNumQueries(2):
            self.client.get("/api/enrollments?limit=50")

    def test_delete_enrollment(self):
        enrollment = Enrollment.objects.create(
            student=self.student, course=self.course
        )
        response = self.client.delete(f"/api/enrollments/{enrollment.id}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Enrollment.objects.filter(id=enrollment.id).exists())

    def test_delete_enrollment_not_found(self):
        response = self.client.delete("/api/enrollments/99999999")
        self.assertEqual(response.status_code, 404)
