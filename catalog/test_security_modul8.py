"""
Automated test Modul 8: Authorization & Security pada Enrollment, Lesson,
Assignment, dan Submission. Kode A01..D14 mengacu pada tabel skenario modul.

Jalankan:
    docker compose exec app python manage.py test catalog.test_security_modul8
"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from catalog.models import Assignment, Course, Enrollment, Lesson, Submission
from users.models import User
from users.security import create_access_token


class Base(TestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(
                username=name, password="TestPass123!", role=role
            )

        self.admin = user("admin_x", "ADMIN")
        self.a = user("dosen_a", "LECTURER")
        self.b = user("dosen_b", "LECTURER")
        self.s1 = user("student_a", "STUDENT")   # peserta Course A
        self.s2 = user("student_b", "STUDENT")   # bukan peserta Course A
        self.s3 = user("student_c", "STUDENT")   # peserta Course A (pembanding)

        self.course = Course.objects.create(code="M8A", title="Modul 8 A", lecturer=self.a)
        self.course_b = Course.objects.create(code="M8B", title="Modul 8 B", lecturer=self.b)
        self.course_a2 = Course.objects.create(code="M8C", title="Modul 8 C", lecturer=self.a)

        Enrollment.objects.create(student=self.s1, course=self.course)
        Enrollment.objects.create(student=self.s3, course=self.course)

        self.lesson = Lesson.objects.create(
            course=self.course, title="Lesson", content="Materi", order=1
        )
        self.lesson_b = Lesson.objects.create(
            course=self.course_b, title="Lesson B", content="Materi B", order=1
        )
        self.task = Assignment.objects.create(
            course=self.course, title="Tugas", deadline=timezone.now() + timedelta(days=7)
        )
        self.task_b = Assignment.objects.create(
            course=self.course_b, title="Tugas B", deadline=timezone.now() + timedelta(days=7)
        )
        self.sub = Submission.objects.create(
            assignment=self.task, student=self.s1, content="Jawaban"
        )
        self.sub_s3 = Submission.objects.create(
            assignment=self.task, student=self.s3, content="Jawaban C"
        )

    # --- helper ---
    def auth(self, user):
        if user is None:
            return {}
        return {"HTTP_AUTHORIZATION": "Bearer " + create_access_token(user)}

    def get(self, url, user=None):
        return self.client.get(url, **self.auth(user))

    def post(self, url, data, user=None):
        return self.client.post(url, data=data, content_type="application/json", **self.auth(user))

    def put(self, url, data, user=None):
        return self.client.put(url, data=data, content_type="application/json", **self.auth(user))

    def patch(self, url, data, user=None):
        return self.client.patch(url, data=data, content_type="application/json", **self.auth(user))

    def delete(self, url, user=None):
        return self.client.delete(url, **self.auth(user))


class Modul8SecurityTest(Base):
    """Empat test contoh dari modul."""

    def test_enroll_other(self):
        r = self.post("/api/enrollments",
                      {"student_id": self.s2.pk, "course_id": self.course.pk}, self.s1)
        self.assertEqual(r.status_code, 403)

    def test_lesson_nonmember(self):
        r = self.get(f"/api/lessons/{self.lesson.pk}", self.s2)
        self.assertEqual(r.status_code, 403)

    def test_assignment_other_lecturer(self):
        r = self.patch(f"/api/assignments/{self.task.pk}", {"title": "Baru"}, self.b)
        self.assertEqual(r.status_code, 403)

    def test_student_cannot_grade(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 90}, self.s1)
        self.assertEqual(r.status_code, 403)
        self.sub.refresh_from_db()
        self.assertIsNone(self.sub.grade)


class LabAEnrollmentTest(Base):
    def test_a01_student_enroll_self(self):
        r = self.post("/api/enrollments",
                      {"student_id": self.s2.pk, "course_id": self.course.pk}, self.s2)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["student_username"], "student_b")

    def test_a02_student_enroll_other(self):
        r = self.post("/api/enrollments",
                      {"student_id": self.s1.pk, "course_id": self.course_b.pk}, self.s2)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Enrollment.objects.filter(student=self.s1, course=self.course_b).exists())

    def test_a03_duplicate_enrollment_409(self):
        data = {"student_id": self.s2.pk, "course_id": self.course.pk}
        self.assertEqual(self.post("/api/enrollments", data, self.s2).status_code, 201)
        self.assertEqual(self.post("/api/enrollments", data, self.s2).status_code, 409)

    def test_a04_student_list_only_own(self):
        Enrollment.objects.create(student=self.s2, course=self.course_b)
        r = self.get("/api/enrollments", self.s1)
        self.assertEqual(r.status_code, 200)
        rows = r.json()
        self.assertTrue(rows)
        self.assertTrue(all(row["student_id"] == self.s1.pk for row in rows))

    def test_a04b_lecturer_list_only_own_courses(self):
        Enrollment.objects.create(student=self.s2, course=self.course_b)
        rows = self.get("/api/enrollments", self.a).json()
        self.assertTrue(rows)
        self.assertTrue(all(row["course_id"] in (self.course.pk, self.course_a2.pk) for row in rows))

    def test_a04c_admin_list_all(self):
        Enrollment.objects.create(student=self.s2, course=self.course_b)
        self.assertEqual(len(self.get("/api/enrollments", self.admin).json()), 3)

    def test_a05_lecturer_detail_other_course(self):
        e = Enrollment.objects.create(student=self.s2, course=self.course_b)
        self.assertEqual(self.get(f"/api/enrollments/{e.pk}", self.a).status_code, 403)
        self.assertEqual(self.get(f"/api/enrollments/{e.pk}", self.b).status_code, 200)

    def test_student_detail_other_student(self):
        e = Enrollment.objects.get(student=self.s3)
        self.assertEqual(self.get(f"/api/enrollments/{e.pk}", self.s1).status_code, 403)

    def test_a06_student_delete_enrollment(self):
        e = Enrollment.objects.get(student=self.s1)
        self.assertEqual(self.delete(f"/api/enrollments/{e.pk}", self.s1).status_code, 403)
        self.assertEqual(self.delete(f"/api/enrollments/{e.pk}", self.a).status_code, 403)
        self.assertTrue(Enrollment.objects.filter(pk=e.pk).exists())

    def test_a07_admin_delete_enrollment(self):
        e = Enrollment.objects.get(student=self.s1)
        self.assertEqual(self.delete(f"/api/enrollments/{e.pk}", self.admin).status_code, 204)

    def test_lecturer_cannot_create_enrollment(self):
        r = self.post("/api/enrollments",
                      {"student_id": self.s2.pk, "course_id": self.course.pk}, self.a)
        self.assertEqual(r.status_code, 403)

    def test_only_admin_put_patch_enrollment(self):
        e = Enrollment.objects.get(student=self.s1)
        data = {"student_id": self.s1.pk, "course_id": self.course_b.pk}
        self.assertEqual(self.put(f"/api/enrollments/{e.pk}", data, self.s1).status_code, 403)
        self.assertEqual(self.patch(f"/api/enrollments/{e.pk}", {"course_id": self.course_b.pk}, self.a).status_code, 403)
        self.assertEqual(self.put(f"/api/enrollments/{e.pk}", data, self.admin).status_code, 200)

    def test_admin_patch_to_duplicate_409(self):
        e = Enrollment.objects.get(student=self.s1)
        r = self.patch(f"/api/enrollments/{e.pk}", {"student_id": self.s3.pk}, self.admin)
        self.assertEqual(r.status_code, 409)

    def test_enroll_non_student_user_400(self):
        r = self.post("/api/enrollments",
                      {"student_id": self.a.pk, "course_id": self.course.pk}, self.admin)
        self.assertEqual(r.status_code, 400)

    def test_enrollment_without_token_401(self):
        self.assertEqual(self.get("/api/enrollments").status_code, 401)
        self.assertEqual(self.post("/api/enrollments", {"student_id": 1, "course_id": 1}).status_code, 401)

    def test_limit_applies_after_permission_filter(self):
        # 3 course lain berisi mahasiswa lain tidak boleh "memakan" kuota limit dosen B
        for i in range(5):
            s = User.objects.create_user(username=f"x{i}", password="x", role="STUDENT")
            Enrollment.objects.create(student=s, course=self.course)
        e_b = Enrollment.objects.create(student=self.s2, course=self.course_b)
        rows = self.get("/api/enrollments?limit=1", self.b).json()
        self.assertEqual([r["id"] for r in rows], [e_b.pk])


class LabBLessonTest(Base):
    def test_b01_member_student_get_lesson(self):
        self.assertEqual(self.get(f"/api/lessons/{self.lesson.pk}", self.s1).status_code, 200)

    def test_b02_non_member_get_lesson(self):
        self.assertEqual(self.get(f"/api/lessons/{self.lesson.pk}", self.s2).status_code, 403)

    def test_b02b_non_member_course_lessons_endpoint(self):
        self.assertEqual(self.get(f"/api/courses/{self.course.pk}/lessons", self.s2).status_code, 403)
        self.assertEqual(self.get(f"/api/courses/{self.course.pk}/lessons", self.s1).status_code, 200)
        self.assertEqual(self.get(f"/api/courses/{self.course.pk}/lessons").status_code, 401)

    def test_b03_student_post_lesson(self):
        r = self.post("/api/lessons",
                      {"course_id": self.course.pk, "title": "X", "order": 5}, self.s1)
        self.assertEqual(r.status_code, 403)

    def test_b04_owner_post_lesson(self):
        r = self.post("/api/lessons",
                      {"course_id": self.course.pk, "title": "Baru", "content": "c", "order": 2}, self.a)
        self.assertEqual(r.status_code, 201)

    def test_post_lesson_to_other_lecturer_course(self):
        r = self.post("/api/lessons",
                      {"course_id": self.course_b.pk, "title": "X", "order": 9}, self.a)
        self.assertEqual(r.status_code, 403)

    def test_b05_other_lecturer_patch(self):
        r = self.patch(f"/api/lessons/{self.lesson.pk}", {"title": "Hack"}, self.b)
        self.assertEqual(r.status_code, 403)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Lesson")

    def test_b06_owner_move_lesson_to_other_lecturer_course(self):
        r = self.patch(f"/api/lessons/{self.lesson.pk}", {"course_id": self.course_b.pk, "order": 7}, self.a)
        self.assertEqual(r.status_code, 403)
        r = self.put(f"/api/lessons/{self.lesson.pk}",
                     {"course_id": self.course_b.pk, "title": "T", "content": "c", "order": 7}, self.a)
        self.assertEqual(r.status_code, 403)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.course_id, self.course.pk)

    def test_owner_move_lesson_to_own_other_course_ok(self):
        r = self.patch(f"/api/lessons/{self.lesson.pk}", {"course_id": self.course_a2.pk}, self.a)
        self.assertEqual(r.status_code, 200)

    def test_b07_admin_delete_lesson(self):
        self.assertEqual(self.delete(f"/api/lessons/{self.lesson.pk}", self.admin).status_code, 204)

    def test_student_and_other_lecturer_cannot_delete_lesson(self):
        self.assertEqual(self.delete(f"/api/lessons/{self.lesson.pk}", self.s1).status_code, 403)
        self.assertEqual(self.delete(f"/api/lessons/{self.lesson.pk}", self.b).status_code, 403)

    def test_list_lessons_filtered_by_role(self):
        ids_student = [r["id"] for r in self.get("/api/lessons", self.s1).json()]
        self.assertEqual(ids_student, [self.lesson.pk])
        self.assertEqual(self.get("/api/lessons", self.s2).json(), [])
        ids_b = [r["id"] for r in self.get("/api/lessons", self.b).json()]
        self.assertEqual(ids_b, [self.lesson_b.pk])
        self.assertEqual(len(self.get("/api/lessons", self.admin).json()), 2)

    def test_duplicate_order_400(self):
        r = self.post("/api/lessons",
                      {"course_id": self.course.pk, "title": "Dup", "order": 1}, self.a)
        self.assertEqual(r.status_code, 400)

    def test_lessons_without_token_401(self):
        self.assertEqual(self.get("/api/lessons").status_code, 401)
        self.assertEqual(self.get(f"/api/lessons/{self.lesson.pk}").status_code, 401)


class LabCAssignmentTest(Base):
    def _body(self, course, **kw):
        d = {"course_id": course.pk, "title": "Tugas Baru", "description": "d",
             "deadline": (timezone.now() + timedelta(days=3)).isoformat()}
        d.update(kw)
        return d

    def test_c01_member_student_get_assignment(self):
        self.assertEqual(self.get(f"/api/assignments/{self.task.pk}", self.s1).status_code, 200)

    def test_c02_non_member_get_assignment(self):
        self.assertEqual(self.get(f"/api/assignments/{self.task.pk}", self.s2).status_code, 403)

    def test_c03_student_post_assignment(self):
        self.assertEqual(self.post("/api/assignments", self._body(self.course), self.s1).status_code, 403)

    def test_c04_owner_post_assignment(self):
        r = self.post("/api/assignments", self._body(self.course), self.a)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["course_code"], "M8A")

    def test_post_assignment_other_lecturer_course(self):
        self.assertEqual(self.post("/api/assignments", self._body(self.course_b), self.a).status_code, 403)

    def test_c05_other_lecturer_patch(self):
        r = self.patch(f"/api/assignments/{self.task.pk}", {"title": "Hack"}, self.b)
        self.assertEqual(r.status_code, 403)

    def test_c06_move_assignment_with_submission_409(self):
        r = self.patch(f"/api/assignments/{self.task.pk}", {"course_id": self.course_a2.pk}, self.a)
        self.assertEqual(r.status_code, 409)
        self.task.refresh_from_db()
        self.assertEqual(self.task.course_id, self.course.pk)

    def test_move_assignment_without_submission_ok(self):
        t = Assignment.objects.create(course=self.course, title="Kosong", deadline=timezone.now())
        r = self.patch(f"/api/assignments/{t.pk}", {"course_id": self.course_a2.pk}, self.a)
        self.assertEqual(r.status_code, 200)

    def test_move_assignment_to_other_lecturer_course_403(self):
        t = Assignment.objects.create(course=self.course, title="Kosong", deadline=timezone.now())
        r = self.patch(f"/api/assignments/{t.pk}", {"course_id": self.course_b.pk}, self.a)
        self.assertEqual(r.status_code, 403)

    def test_c07_admin_delete_assignment_without_submission(self):
        t = Assignment.objects.create(course=self.course, title="Kosong", deadline=timezone.now())
        self.assertEqual(self.delete(f"/api/assignments/{t.pk}", self.admin).status_code, 204)

    def test_owner_delete_cascades_submission(self):
        self.assertEqual(self.delete(f"/api/assignments/{self.task.pk}", self.a).status_code, 204)
        self.assertFalse(Submission.objects.filter(pk=self.sub.pk).exists())

    def test_student_cannot_delete_or_put(self):
        self.assertEqual(self.delete(f"/api/assignments/{self.task.pk}", self.s1).status_code, 403)
        self.assertEqual(self.put(f"/api/assignments/{self.task.pk}", self._body(self.course), self.s1).status_code, 403)

    def test_owner_put_assignment_ok(self):
        r = self.put(f"/api/assignments/{self.task.pk}", self._body(self.course, title="Revisi"), self.a)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["title"], "Revisi")

    def test_patch_empty_body_400(self):
        self.assertEqual(self.patch(f"/api/assignments/{self.task.pk}", {}, self.a).status_code, 400)

    def test_list_assignments_filtered_by_role(self):
        self.assertEqual([r["id"] for r in self.get("/api/assignments", self.s1).json()], [self.task.pk])
        self.assertEqual(self.get("/api/assignments", self.s2).json(), [])
        self.assertEqual([r["id"] for r in self.get("/api/assignments", self.b).json()], [self.task_b.pk])
        self.assertEqual(len(self.get("/api/assignments", self.admin).json()), 2)

    def test_assignments_without_token_401(self):
        self.assertEqual(self.get("/api/assignments").status_code, 401)


class LabDSubmissionTest(Base):
    def setUp(self):
        super().setUp()
        # s1 sudah punya Submission (self.sub); tugas baru agar POST tidak bentrok
        self.task2 = Assignment.objects.create(
            course=self.course, title="Tugas-2", deadline=timezone.now() + timedelta(days=2)
        )

    def _new(self, student, **kw):
        d = {"assignment_id": self.task2.pk, "student_id": student.pk, "content": "Jawaban Tugas-2"}
        d.update(kw)
        return d

    def test_d01_member_student_post_own_without_grade(self):
        r = self.post("/api/submissions", self._new(self.s1), self.s1)
        self.assertEqual(r.status_code, 201)
        self.assertIsNone(r.json()["grade"])

    def test_d02_student_post_with_grade_zero(self):
        r = self.post("/api/submissions", self._new(self.s1, grade=0), self.s1)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Submission.objects.filter(assignment=self.task2).exists())

    def test_d02b_student_post_with_grade_null(self):
        r = self.post("/api/submissions", self._new(self.s1, grade=None), self.s1)
        self.assertEqual(r.status_code, 403)

    def test_d03_student_post_for_other_student(self):
        r = self.post("/api/submissions", self._new(self.s3), self.s1)
        self.assertEqual(r.status_code, 403)

    def test_d04_non_member_student_post(self):
        r = self.post("/api/submissions", self._new(self.s2), self.s2)
        self.assertEqual(r.status_code, 403)

    def test_d05_student_get_other_submission(self):
        self.assertEqual(self.get(f"/api/submissions/{self.sub_s3.pk}", self.s1).status_code, 403)
        self.assertEqual(self.get(f"/api/submissions/{self.sub.pk}", self.s1).status_code, 200)

    def test_d06_student_patch_own_content_before_grade(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"content": "Jawaban revisi"}, self.s1)
        self.assertEqual(r.status_code, 200)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.content, "Jawaban revisi")

    def test_d07_owner_lecturer_patch_grade(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 90}, self.a)
        self.assertEqual(r.status_code, 200)
        self.sub.refresh_from_db()
        self.assertEqual(float(self.sub.grade), 90.0)

    def test_d08_owner_lecturer_patch_content(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"content": "Diubah dosen"}, self.a)
        self.assertEqual(r.status_code, 403)
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"content": "x", "grade": 80}, self.a)
        self.assertEqual(r.status_code, 403)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.content, "Jawaban")
        self.assertIsNone(self.sub.grade)

    def test_d09_other_lecturer_patch_grade(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 90}, self.b)
        self.assertEqual(r.status_code, 403)

    def test_d10_student_revise_after_graded(self):
        self.sub.grade = 75
        self.sub.save()
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"content": "Revisi terlambat"}, self.s1)
        self.assertEqual(r.status_code, 403)
        r = self.put(f"/api/submissions/{self.sub.pk}", self._new(self.s1, assignment_id=self.task.pk), self.s1)
        self.assertEqual(r.status_code, 403)

    def test_d10b_grade_zero_counts_as_graded(self):
        self.sub.grade = 0
        self.sub.save()
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"content": "x"}, self.s1)
        self.assertEqual(r.status_code, 403)

    def test_d11_student_delete_submission(self):
        self.assertEqual(self.delete(f"/api/submissions/{self.sub.pk}", self.s1).status_code, 403)
        self.assertEqual(self.delete(f"/api/submissions/{self.sub.pk}", self.a).status_code, 403)
        self.assertTrue(Submission.objects.filter(pk=self.sub.pk).exists())

    def test_d12_admin_delete_submission(self):
        self.assertEqual(self.delete(f"/api/submissions/{self.sub.pk}", self.admin).status_code, 204)

    def test_d13_grade_out_of_range_400(self):
        for bad in (101, -1, 100.01):
            r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": bad}, self.a)
            self.assertEqual(r.status_code, 400, bad)
        self.sub.refresh_from_db()
        self.assertIsNone(self.sub.grade)

    def test_grade_more_than_two_decimals_400(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 85.555}, self.a)
        self.assertEqual(r.status_code, 400)

    def test_grade_boundaries_ok(self):
        for good in (0, 100, 87.5):
            r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": good}, self.a)
            self.assertEqual(r.status_code, 200, good)

    def test_d14_submission_without_token_401(self):
        self.assertEqual(self.get("/api/submissions").status_code, 401)
        self.assertEqual(self.get(f"/api/submissions/{self.sub.pk}").status_code, 401)
        self.assertEqual(self.post("/api/submissions", self._new(self.s1)).status_code, 401)

    def test_lecturer_cannot_create_or_put_submission(self):
        self.assertEqual(self.post("/api/submissions", self._new(self.s1), self.a).status_code, 403)
        self.assertEqual(self.put(f"/api/submissions/{self.sub.pk}", self._new(self.s1, assignment_id=self.task.pk), self.a).status_code, 403)

    def test_student_cannot_change_assignment_or_student(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"assignment_id": self.task2.pk}, self.s1)
        self.assertEqual(r.status_code, 403)
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"student_id": self.s3.pk}, self.s1)
        self.assertEqual(r.status_code, 403)

    def test_student_cannot_send_grade_via_patch(self):
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 100}, self.s1)
        self.assertEqual(r.status_code, 403)
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 0}, self.s1)
        self.assertEqual(r.status_code, 403)

    def test_student_put_own_before_grade_ok(self):
        r = self.put(f"/api/submissions/{self.sub.pk}",
                     {"assignment_id": self.task.pk, "student_id": self.s1.pk, "content": "PUT baru"}, self.s1)
        self.assertEqual(r.status_code, 200)
        self.sub.refresh_from_db()
        self.assertEqual(self.sub.content, "PUT baru")

    def test_student_put_other_students_submission_403(self):
        r = self.put(f"/api/submissions/{self.sub_s3.pk}",
                     {"assignment_id": self.task.pk, "student_id": self.s1.pk, "content": "x"}, self.s1)
        self.assertEqual(r.status_code, 403)

    def test_admin_can_create_and_grade(self):
        r = self.post("/api/submissions", self._new(self.s1, grade=88), self.admin)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.json()["grade"]), 88.0)

    def test_admin_create_for_non_member_403(self):
        r = self.post("/api/submissions", self._new(self.s2), self.admin)
        self.assertEqual(r.status_code, 403)

    def test_admin_create_for_non_student_400(self):
        r = self.post("/api/submissions", self._new(self.a), self.admin)
        self.assertEqual(r.status_code, 400)

    def test_submission_assignment_not_found_404(self):
        r = self.post("/api/submissions", self._new(self.s1, assignment_id=99999999), self.s1)
        self.assertEqual(r.status_code, 404)

    def test_lecturer_can_still_grade_after_student_unenrolled(self):
        Enrollment.objects.filter(student=self.s1, course=self.course).delete()
        r = self.patch(f"/api/submissions/{self.sub.pk}", {"grade": 70}, self.a)
        self.assertEqual(r.status_code, 200)

    def test_list_submissions_filtered_by_role(self):
        self.assertEqual([r["id"] for r in self.get("/api/submissions", self.s1).json()], [self.sub.pk])
        self.assertEqual(self.get("/api/submissions", self.s2).json(), [])
        self.assertEqual(len(self.get("/api/submissions", self.a).json()), 2)
        self.assertEqual(self.get("/api/submissions", self.b).json(), [])
        self.assertEqual(len(self.get("/api/submissions", self.admin).json()), 2)

    def test_lecturer_detail_other_course_submission_403(self):
        self.assertEqual(self.get(f"/api/submissions/{self.sub.pk}", self.b).status_code, 403)
        self.assertEqual(self.get(f"/api/submissions/{self.sub.pk}", self.a).status_code, 200)

    def test_submission_list_query_count_constant(self):
        for i in range(6):
            s = User.objects.create_user(username=f"q{i}", password="x", role="STUDENT")
            Enrollment.objects.create(student=s, course=self.course)
            Submission.objects.create(assignment=self.task2, student=s, content="x")
        # 1 query autentikasi + 1 query Submission (select_related)
        with self.assertNumQueries(2):
            self.get("/api/submissions?limit=50", self.admin)
