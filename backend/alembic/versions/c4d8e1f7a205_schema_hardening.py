"""schema hardening and idempotent demo seed

Revision ID: c4d8e1f7a205
Revises: b8e4d2f6a103
Create Date: 2026-12-01 12:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c4d8e1f7a205"
down_revision: str | None = "b8e4d2f6a103"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEMO_LOCATION_ID = "12000000-0000-4000-8000-000000000001"
DEMO_ZONE_ID = "12000000-0000-4000-8000-000000000002"
DEMO_SENSOR_ID = "12000000-0000-4000-8000-000000000003"
DEMO_READING_ID = "12000000-0000-4000-8000-000000000004"
DEMO_HTTP_SENSOR_ID = "12000000-0000-4000-8000-000000000005"


def upgrade() -> None:
    op.create_index(
        "ix_devices_role_tracking",
        "devices",
        ["role", "tracking_enabled"],
        unique=False,
    )
    op.create_index(
        "ix_alerts_location_created_at",
        "alerts",
        ["location_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_alerts_zone_created_at",
        "alerts",
        ["zone_id", "created_at"],
        unique=False,
    )

    op.execute(
        f"""
        INSERT INTO locations (id, name)
        VALUES ('{DEMO_LOCATION_ID}', 'Phase 12 Demo Greenhouse')
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO zones (
            id, location_id, name, moisture_threshold_low,
            moisture_threshold_high, schedule
        )
        VALUES (
            '{DEMO_ZONE_ID}', '{DEMO_LOCATION_ID}', 'Demo Bench',
            0.2000, 0.6000, '{{}}'::jsonb
        )
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO devices (
            id, device_type, role, device_family, display_name,
            default_config, zone_id, location_id,
            sampling_interval_seconds, tracking_enabled
        )
        VALUES (
            '{DEMO_SENSOR_ID}', 'moisture_sensor', 'sensor', 'simulation',
            'Live Demo Moisture',
            '{{"protocol":"simulation","unit":"vwc","range":[0.2,0.6]}}'::jsonb,
            '{DEMO_ZONE_ID}', '{DEMO_LOCATION_ID}', 5, true
        )
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO sensor_readings (id, device_id, value, unit, source)
        VALUES ('{DEMO_READING_ID}', '{DEMO_SENSOR_ID}', 0.4200, 'vwc', 'simulation')
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO devices (
            id, device_type, role, device_family, display_name,
            default_config, zone_id, location_id,
            sampling_interval_seconds, tracking_enabled
        )
        VALUES (
            '{DEMO_HTTP_SENSOR_ID}', 'moisture_sensor', 'sensor', 'edge',
            'HTTP Demo Moisture',
            '{{"protocol":"http","unit":"vwc"}}'::jsonb,
            '{DEMO_ZONE_ID}', '{DEMO_LOCATION_ID}', 30, true
        )
        ON CONFLICT (id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM sensor_readings WHERE id = '{DEMO_READING_ID}'")
    op.execute(f"DELETE FROM devices WHERE id = '{DEMO_HTTP_SENSOR_ID}'")
    op.execute(f"DELETE FROM devices WHERE id = '{DEMO_SENSOR_ID}'")
    op.execute(f"DELETE FROM zones WHERE id = '{DEMO_ZONE_ID}'")
    op.execute(f"DELETE FROM locations WHERE id = '{DEMO_LOCATION_ID}'")
    op.drop_index("ix_alerts_zone_created_at", table_name="alerts")
    op.drop_index("ix_alerts_location_created_at", table_name="alerts")
    op.drop_index("ix_devices_role_tracking", table_name="devices")
