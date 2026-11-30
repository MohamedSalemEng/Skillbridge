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
