"""
Automated test Modul 7: Authentication (JWT), RBAC, dan Course Ownership.
Nomor M7-xx mengacu pada tabel skenario pengujian di modul.

Jalankan:
    docker compose exec app python manage.py test catalog.test_auth
"""
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.test import TestCase

from catalog.models import Course
from users.models import User
from users.security import create_access_token


def bearer(user):
    return f"Bearer {create_access_token(user)}"


class AuthTestBase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="adm", password="test12345", role="ADMIN"
        )
        self.lec_a = User.objects.create_user(
            username="lec_a", password="test12345", role="LECTURER"
        )
        self.lec_b = User.objects.create_user(
            username="lec_b", password="test12345", role="LECTURER"
        )
        self.student = User.objects.create_user(
            username="stud", password="test12345", role="STUDENT"
        )
        self.course_a = Course.objects.create(
            code="CA01", title="Course A", lecturer=self.lec_a
        )

    def _post_course(self, user, lecturer_id, code="NEW01"):
        kwargs = {}
        if user is not None:
            kwargs["HTTP_AUTHORIZATION"] = bearer(user)
        return self.client.post(
            "/api/courses",
            data={"code": code, "title": "Course Baru", "lecturer_id": lecturer_id},
            content_type="application/json",
            **kwargs,
        )

    def _put(self, user, course, lecturer_id=None):
        kwargs = {}
        if user is not None:
            kwargs["HTTP_AUTHORIZATION"] = bearer(user)
        return self.client.put(
            f"/api/courses/{course.id}",
            data={
                "code": course.code,
                "title": "Judul PUT",
                "lecturer_id": lecturer_id or course.lecturer_id,
                "description": "d",
                "is_active": True,
            },
            content_type="application/json",
            **kwargs,
        )

    def _patch(self, user, course_id, data):
        kwargs = {}
        if user is not None:
            kwargs["HTTP_AUTHORIZATION"] = bearer(user)
        return self.client.patch(
            f"/api/courses/{course_id}",
            data=data,
            content_type="application/json",
            **kwargs,
        )

    def _delete(self, user, course_id):
        kwargs = {}
        if user is not None:
            kwargs["HTTP_AUTHORIZATION"] = bearer(user)
        return self.client.delete(f"/api/courses/{course_id}", **kwargs)


class AuthenticationTest(AuthTestBase):
    def test_m7_01_login_success(self):  # M7-01
        r = self.client.post(
            "/api/auth/login",
            data={"username": "lec_a", "password": "test12345"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("access_token", r.json())
        self.assertEqual(r.json()["token_type"], "bearer")

    def test_m7_02_login_wrong_password(self):  # M7-02
        r = self.client.post(
            "/api/auth/login",
            data={"username": "lec_a", "password": "salah"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 401)
        self.assertNotIn("access_token", r.json())

    def test_login_inactive_user(self):
        self.lec_a.is_active = False
        self.lec_a.save()
        r = self.client.post(
            "/api/auth/login",
            data={"username": "lec_a", "password": "test12345"},
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 401)

    def test_m7_03_me_valid_token(self):  # M7-03
        r = self.client.get("/api/auth/me", HTTP_AUTHORIZATION=bearer(self.lec_a))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(
            r.json(),
            {"id": self.lec_a.pk, "username": "lec_a", "role": "LECTURER"},
        )

    def test_m7_04_me_no_token(self):  # M7-04
        r = self.client.get("/api/auth/me")
        self.assertEqual(r.status_code, 401)

    def test_m7_05_me_tampered_token(self):  # M7-05
        token = create_access_token(self.lec_a)
        tampered = token[:-3] + ("abc" if token[-3:] != "abc" else "xyz")
        r = self.client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {tampered}")
        self.assertEqual(r.status_code, 401)

    def test_m7_05b_me_token_signed_with_other_secret(self):
        now = datetime.now(timezone.utc)
        fake = jwt.encode(
            {"sub": str(self.admin.pk), "iat": now, "exp": now + timedelta(minutes=5)},
            "secret-palsu-yang-cukup-panjang-123456",
            algorithm="HS256",
        )
        r = self.client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {fake}")
        self.assertEqual(r.status_code, 401)

    def test_m7_06_me_expired_token(self):  # M7-06
        now = datetime.now(timezone.utc)
        expired = jwt.encode(
            {
                "sub": str(self.lec_a.pk),
                "iat": now - timedelta(hours=2),
                "exp": now - timedelta(hours=1),
            },
            settings.JWT_SECRET,
            algorithm="HS256",
        )
        r = self.client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {expired}")
        self.assertEqual(r.status_code, 401)

    def test_me_token_of_deleted_user(self):
        token = create_access_token(self.student)
        self.student.delete()
        r = self.client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(r.status_code, 401)


class RBACTest(AuthTestBase):
    def test_m7_07_student_cannot_create_course(self):  # M7-07
        r = self._post_course(self.student, self.lec_a.pk)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Course.objects.filter(code="NEW01").exists())

    def test_m7_14_student_cannot_delete_course(self):  # M7-14
        r = self._delete(self.student, self.course_a.id)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Course.objects.filter(id=self.course_a.id).exists())

    def test_student_cannot_put_or_patch_course(self):
        self.assertEqual(self._put(self.student, self.course_a).status_code, 403)
        self.assertEqual(
            self._patch(self.student, self.course_a.id, {"title": "x"}).status_code,
            403,
        )

    def test_m7_16_admin_can_create_course(self):  # M7-16
        r = self._post_course(self.admin, self.lec_a.pk, code="ADM01")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["lecturer_username"], "lec_a")

    def test_m7_20_post_course_without_token(self):  # M7-20
        r = self._post_course(None, self.lec_a.pk)
        self.assertEqual(r.status_code, 401)

    def test_m7_21_write_course_without_token(self):  # M7-21
        self.assertEqual(self._put(None, self.course_a).status_code, 401)
        self.assertEqual(
            self._patch(None, self.course_a.id, {"title": "x"}).status_code, 401
        )
        self.assertEqual(self._delete(None, self.course_a.id).status_code, 401)
        self.assertTrue(Course.objects.filter(id=self.course_a.id).exists())

    def test_read_course_remains_public(self):
        self.assertEqual(self.client.get("/api/courses").status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/courses/{self.course_a.id}").status_code, 200
        )


class CourseOwnershipTest(AuthTestBase):
    def test_m7_08_lecturer_creates_own_course(self):  # M7-08
        r = self._post_course(self.lec_a, self.lec_a.pk)
        self.assertEqual(r.status_code, 201)

    def test_m7_09_lecturer_creates_for_other_lecturer(self):  # M7-09
        r = self._post_course(self.lec_a, self.lec_b.pk)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Course.objects.filter(code="NEW01").exists())

    def test_m7_10_owner_put_and_patch(self):  # M7-10
        self.assertEqual(self._put(self.lec_a, self.course_a).status_code, 200)
        r = self._patch(self.lec_a, self.course_a.id, {"title": "Patch Owner"})
        self.assertEqual(r.status_code, 200)
        self.course_a.refresh_from_db()
        self.assertEqual(self.course_a.title, "Patch Owner")

    def test_m7_11_other_lecturer_cannot_put_or_patch(self):  # M7-11
        self.assertEqual(self._put(self.lec_b, self.course_a).status_code, 403)
        r = self._patch(self.lec_b, self.course_a.id, {"title": "Hack"})
        self.assertEqual(r.status_code, 403)
        self.course_a.refresh_from_db()
        self.assertEqual(self.course_a.title, "Course A")

    def test_m7_12_lecturer_cannot_transfer_ownership(self):  # M7-12
        r = self._put(self.lec_a, self.course_a, lecturer_id=self.lec_b.pk)
        self.assertEqual(r.status_code, 403)
        r = self._patch(self.lec_a, self.course_a.id, {"lecturer_id": self.lec_b.pk})
        self.assertEqual(r.status_code, 403)
        self.course_a.refresh_from_db()
        self.assertEqual(self.course_a.lecturer_id, self.lec_a.pk)

    def test_m7_13_admin_can_put_and_patch(self):  # M7-13
        self.assertEqual(self._put(self.admin, self.course_a).status_code, 200)
        self.assertEqual(
            self._patch(self.admin, self.course_a.id, {"title": "By Admin"}).status_code,
            200,
        )

    def test_admin_can_transfer_ownership(self):
        r = self._patch(self.admin, self.course_a.id, {"lecturer_id": self.lec_b.pk})
        self.assertEqual(r.status_code, 200)
        self.course_a.refresh_from_db()
        self.assertEqual(self.course_a.lecturer_id, self.lec_b.pk)

    def test_m7_15_course_not_found_with_permitted_token(self):  # M7-15
        self.assertEqual(self.client.get("/api/courses/99999999").status_code, 404)
        r = self.client.put(
            "/api/courses/99999999",
            data={
                "code": "X", "title": "X", "lecturer_id": self.lec_a.pk,
                "description": "", "is_active": True,
            },
            content_type="application/json",
            HTTP_AUTHORIZATION=bearer(self.lec_a),
        )
        self.assertEqual(r.status_code, 404)

    def test_m7_17_owner_deletes_own_course(self):  # M7-17
        r = self._delete(self.lec_a, self.course_a.id)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Course.objects.filter(id=self.course_a.id).exists())

    def test_m7_18_other_lecturer_cannot_delete(self):  # M7-18
        r = self._delete(self.lec_b, self.course_a.id)
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Course.objects.filter(id=self.course_a.id).exists())

    def test_m7_19_admin_deletes_lecturer_course(self):  # M7-19
        r = self._delete(self.admin, self.course_a.id)
        self.assertEqual(r.status_code, 204)

    def test_patch_null_field_rejected(self):
        r = self._patch(self.lec_a, self.course_a.id, {"title": None})
        self.assertEqual(r.status_code, 400)
