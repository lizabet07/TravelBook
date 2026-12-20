-- Run in the selected TravelBook database as its deployment owner.
-- Map a dedicated login to a database user with default schema dbo separately.
IF DATABASE_PRINCIPAL_ID(N'travelbook_runtime') IS NULL
    EXEC (N'CREATE ROLE travelbook_runtime AUTHORIZATION dbo');

GRANT SELECT ON dbo.users TO travelbook_runtime;
GRANT EXECUTE ON dbo.register_travelbook_user TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE ON dbo.auth_sessions TO travelbook_runtime;
GRANT SELECT ON dbo.countries TO travelbook_runtime;
GRANT SELECT ON dbo.cities TO travelbook_runtime;
GRANT SELECT ON dbo.expense_categories TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.attractions TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.catalog_photos TO travelbook_runtime;
GRANT SELECT, INSERT, DELETE ON dbo.favorites TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.reviews TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.trips TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.trip_members TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE ON dbo.trip_invitations TO travelbook_runtime;
GRANT SELECT, INSERT, DELETE ON dbo.trip_cities TO travelbook_runtime;
GRANT SELECT, INSERT, DELETE ON dbo.trip_photos TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.trip_plan_items TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.packing_items TO travelbook_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON dbo.expenses TO travelbook_runtime;

-- After verifying that the user has no inherited broad permissions:
-- ALTER ROLE travelbook_runtime ADD MEMBER [TravelBookApp];
