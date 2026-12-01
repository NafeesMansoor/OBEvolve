"""Aggregates all v1 endpoint routers under `settings.api_v1_prefix`."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    academic_ops,
    assessment,
    audit,
    auth,
    course_change_requests,
    course_files,
    course_types,
    curriculum,
    curriculum_framework,
    grading,
    improvement,
    institutions,
    marks,
    notifications,
    org,
    platform_auth,
    platform_raw_data,
    program_roles,
    raw_data,
    role_templates,
    search,
    system,
    term_commit,
    users,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(platform_auth.router, prefix="/platform-auth", tags=["platform-auth"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(institutions.router, prefix="/institutions", tags=["institutions"])
api_router.include_router(
    role_templates.router, prefix="/role-templates", tags=["role-templates"]
)
api_router.include_router(org.router, prefix="/org", tags=["organization"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(curriculum.router, prefix="/curriculum", tags=["curriculum"])
api_router.include_router(
    curriculum_framework.router, prefix="/curriculum", tags=["curriculum-framework"]
)
api_router.include_router(academic_ops.router, prefix="/academic", tags=["academic"])
api_router.include_router(grading.router, prefix="/grading", tags=["grading"])
api_router.include_router(assessment.router, prefix="/assessment", tags=["assessment"])
api_router.include_router(marks.router, prefix="/marks", tags=["marks"])
api_router.include_router(course_files.router, prefix="/course-files", tags=["course-files"])
api_router.include_router(course_types.router, prefix="/course-types", tags=["course-types"])
api_router.include_router(
    course_change_requests.router,
    prefix="/course-change-requests",
    tags=["course-change-requests"],
)
api_router.include_router(
    improvement.router, prefix="/improvement-plans", tags=["improvement-plans"]
)
api_router.include_router(raw_data.router, prefix="/raw-data", tags=["raw-data"])
api_router.include_router(
    platform_raw_data.router, prefix="/platform-raw-data", tags=["platform-raw-data"]
)
api_router.include_router(
    program_roles.router, prefix="/program-roles", tags=["program-roles"]
)
api_router.include_router(term_commit.router, prefix="/term-commit", tags=["term-commit"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
