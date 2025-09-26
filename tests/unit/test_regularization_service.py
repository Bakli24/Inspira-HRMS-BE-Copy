from datetime import date, time
from uuid import uuid4

import pytest
from unittest.mock import AsyncMock, MagicMock

from src.models.regularization import RegularizationReason, RegularizationStatus, RegularizationRequest
from src.services.regularization_service import RegularizationService, RegularizationError
from tests.templates.test_service_template import TestServiceTemplate


class TestRegularizationService(TestServiceTemplate):

    @pytest.fixture
    def service(self, mock_db):
        return RegularizationService(mock_db)

    async def test_submit_regularization_request(self, service, sample_uuid, mock_db):
        # Test regularization request submission
        from datetime import date, timedelta
        yesterday = date.today() - timedelta(days=1)

        # Mock employee query
        mock_employee = AsyncMock()
        mock_employee.id = sample_uuid
        mock_employee.employee_id = "EMP001"
        mock_employee.manager_l1_id = sample_uuid

        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_employee

        # Mock validation methods
        service.validate_regularization_request = AsyncMock()
        service._send_submission_notifications = AsyncMock()

        result = await service.submit_regularization_request(
            employee_id=sample_uuid,
            regularization_date=yesterday,
            reason_code=RegularizationReason.FORGOT_TO_PUNCH_OUT,
            employee_comment="Forgot to punch out",
            proposed_punch_in=time(9, 0),
            proposed_punch_out=time(18, 0)
        )

        assert result is not None
        assert result.employee_id == sample_uuid
        assert result.status == RegularizationStatus.PENDING

    async def test_approve_regularization_request(self, service, sample_uuid, mock_db):
        # Test regularization approval
        mock_request = AsyncMock()
        mock_request.id = sample_uuid
        mock_request.employee_id = sample_uuid
        mock_request.approver_id = sample_uuid
        mock_request.status = RegularizationStatus.PENDING
        mock_request.regularization_date = date.today() - timedelta(days=1)
        mock_request.proposed_punch_in = time(9, 0)
        mock_request.proposed_punch_out = time(18, 0)

        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_request

        # Mock helper methods
        service._create_or_update_punch_record = AsyncMock()
        service.get_or_create_quota = AsyncMock()
        service._send_approval_notifications = AsyncMock()

        result = await service.approve_regularization_request(
            request_id=sample_uuid,
            approver_id=sample_uuid,
            decision_reason="Approved by manager"
        )

        assert result.status == RegularizationStatus.APPROVED
        mock_db.commit.assert_called_once()

    async def test_reject_regularization_request(self, service, sample_uuid, mock_db):
        # Test regularization rejection
        mock_request = AsyncMock()
        mock_request.id = sample_uuid
        mock_request.employee_id = sample_uuid
        mock_request.approver_id = sample_uuid
        mock_request.status = RegularizationStatus.PENDING

        mock_db.execute.return_value.scalar_one_or_none.return_value = mock_request

        # Mock helper methods
        service._send_rejection_notifications = AsyncMock()

        result = await service.reject_regularization_request(
            request_id=sample_uuid,
            approver_id=sample_uuid,
            decision_reason="Invalid request"
        )

        assert result.status == RegularizationStatus.REJECTED
        mock_db.commit.assert_called_once()

    async def test_get_regularization_history(self, service, sample_uuid, mock_db):
        # Test getting employee regularization history
        mock_requests = [
            AsyncMock(id=sample_uuid, status=RegularizationStatus.APPROVED),
            AsyncMock(id=uuid4(), status=RegularizationStatus.PENDING),
        ]

        mock_db.execute.return_value.scalars.return_value.all.return_value = mock_requests

        result = await service.get_regularization_history(sample_uuid)

        assert len(result) == 2
        assert result[0].status == RegularizationStatus.APPROVED

    async def test_validate_regularization_request_future_date(self, service, sample_uuid):
        # Test validation with future date - should raise error
        from datetime import date, timedelta
        future_date = date.today() + timedelta(days=1)

        with pytest.raises(RegularizationError) as exc_info:
            await service.validate_regularization_request(
                employee_id=sample_uuid,
                regularization_date=future_date
            )

        assert exc_info.value.code == "ERR_INVALID_DATE"
