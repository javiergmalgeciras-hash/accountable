from datetime import date

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class StudentWrite(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=1, max_length=40)
    group_ids: list[int] = Field(default_factory=list, alias="groupIds")
    email: str | None = Field(default=None, max_length=254)
    initial_password: SecretStr | None = Field(default=None, alias="initialPassword")


class StudentUpdateWrite(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=1, max_length=40)
    group_ids: list[int] = Field(default_factory=list, alias="groupIds")
    reason: str = Field(min_length=1, max_length=1000)


class StudentDeactivationWrite(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class WeeklyScheduleWrite(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    weekday: int = Field(ge=0, le=6)
    start_time: str = Field(alias="startTime", pattern=r"^\d{2}:\d{2}$")
    duration_minutes: int | None = Field(
        default=None, alias="durationMinutes", ge=1, le=360
    )


class GroupWrite(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=1, max_length=120)
    level: str = Field(min_length=1, max_length=40)
    modality: str = Field(min_length=1, max_length=40)
    weekly_schedule: list[WeeklyScheduleWrite] | None = Field(
        default=None, alias="weeklySchedule"
    )
    weekday: int | None = Field(default=None, ge=0, le=6)
    start_time: str | None = Field(default=None, alias="startTime")
    recurrence: str = "Semanal"
    end_date: date | None = Field(default=None, alias="endDate")
    one_off_date: date | None = Field(default=None, alias="oneOffDate")
    class_type: str = Field(default="group", alias="classType")
    capacity: int = Field(ge=1)
    student_ids: list[int] = Field(default_factory=list, alias="studentIds")


class PasswordChange(BaseModel):
    password: SecretStr = Field(min_length=1, max_length=256)


class StudentAccountWrite(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    initial_password: SecretStr = Field(
        min_length=1, max_length=256, alias="initialPassword"
    )


class AbsenceWrite(BaseModel):
    student_id: int = Field(alias="studentId")
    session_id: int = Field(alias="sessionId")


class RecoveryWrite(BaseModel):
    absence_id: int = Field(alias="absenceId")
    session_id: int = Field(alias="sessionId")


class PortalAbsenceWrite(BaseModel):
    session_id: int = Field(alias="sessionId")


class PolicyWrite(BaseModel):
    notice_hours: int = Field(alias="noticeHours", ge=0, strict=True)
    recovery_days: int = Field(alias="recoveryDays", ge=1, strict=True)
    reason: str = Field(min_length=1, max_length=1000)


class CorrectionWrite(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)
    replacement_session_id: int | None = Field(
        default=None, alias="replacementSessionId"
    )


class MoveRecoveryWrite(CorrectionWrite):
    session_id: int = Field(alias="sessionId")


class StudentProfileCorrection(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=1, max_length=40)
    reason: str = Field(min_length=1, max_length=1000)


class GroupCorrectionWrite(GroupWrite):
    reason: str = Field(min_length=1, max_length=1000)


class GroupUpdateWrite(GroupWrite):
    reason: str = Field(min_length=1, max_length=1000)


class CalendarDayWrite(BaseModel):
    is_non_working: bool = Field(default=True, alias="isNonWorking")
    note: str | None = None


class ManualSessionWrite(BaseModel):
    group_id: int = Field(alias="groupId")
    starts_at: str = Field(alias="startsAt")
