"""Fixed value sets shared by the models, schemas and routers."""
import enum


class Role(str, enum.Enum):
    student = "student"
    employer = "employer"
    admin = "admin"


class OpportunityType(str, enum.Enum):
    internship = "internship"
    project = "project"


class ListingStatus(str, enum.Enum):
    pending_approval = "pending_approval"
    approved = "approved"
    removed = "removed"
    closed = "closed"


class ApplicationStatus(str, enum.Enum):
    pending = "pending"
    under_review = "under_review"
    shortlisted = "shortlisted"
    accepted = "accepted"
    rejected = "rejected"


class InterviewStatus(str, enum.Enum):
    proposed = "proposed"                          # employer offered time slots, student has not picked one
    confirmed = "confirmed"                        # student picked a slot
    reschedule_requested = "reschedule_requested"  # student asked for other times
    cancelled = "cancelled"
    completed = "completed"


class InterviewMode(str, enum.Enum):
    online = "online"
    in_person = "in_person"
    phone = "phone"


ACTIVE_INTERVIEW = (InterviewStatus.proposed, InterviewStatus.confirmed, InterviewStatus.reschedule_requested)
