--
-- PostgreSQL database dump
--

-- Dumped from database version 14.18 (Ubuntu 14.18-0ubuntu0.22.04.1)
-- Dumped by pg_dump version 14.18 (Ubuntu 14.18-0ubuntu0.22.04.1)

-- Started on 2025-07-25 16:14:56 IST

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

ALTER TABLE IF EXISTS ONLY public.uploaded_files DROP CONSTRAINT IF EXISTS uploaded_files_uploaded_by_fkey;
ALTER TABLE IF EXISTS ONLY public.uploaded_files DROP CONSTRAINT IF EXISTS uploaded_files_processed_by_fkey;
ALTER TABLE IF EXISTS ONLY public.uploaded_files DROP CONSTRAINT IF EXISTS uploaded_files_deleted_by_fkey;
ALTER TABLE IF EXISTS ONLY public.shifts DROP CONSTRAINT IF EXISTS shifts_updated_by_id_fkey;
ALTER TABLE IF EXISTS ONLY public.shifts DROP CONSTRAINT IF EXISTS shifts_created_by_id_fkey;
ALTER TABLE IF EXISTS ONLY public.shift_schedule_uploads DROP CONSTRAINT IF EXISTS shift_schedule_uploads_uploaded_by_fkey;
ALTER TABLE IF EXISTS ONLY public.shift_schedule_uploads DROP CONSTRAINT IF EXISTS shift_schedule_uploads_processed_by_fkey;
ALTER TABLE IF EXISTS ONLY public.shift_schedule_uploads DROP CONSTRAINT IF EXISTS shift_schedule_uploads_file_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_submissions DROP CONSTRAINT IF EXISTS roster_submissions_submitted_by_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_submissions DROP CONSTRAINT IF EXISTS roster_submissions_processed_by_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_processing_logs DROP CONSTRAINT IF EXISTS roster_processing_logs_roster_submission_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_entries DROP CONSTRAINT IF EXISTS roster_entries_shift_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_entries DROP CONSTRAINT IF EXISTS roster_entries_roster_submission_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_entries DROP CONSTRAINT IF EXISTS roster_entries_location_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roster_entries DROP CONSTRAINT IF EXISTS roster_entries_employee_id_fkey;
ALTER TABLE IF EXISTS ONLY public.roles DROP CONSTRAINT IF EXISTS roles_parent_role_id_fkey;
ALTER TABLE IF EXISTS ONLY public.role_permissions DROP CONSTRAINT IF EXISTS role_permissions_role_id_fkey;
ALTER TABLE IF EXISTS ONLY public.role_permissions DROP CONSTRAINT IF EXISTS role_permissions_permission_id_fkey;
ALTER TABLE IF EXISTS ONLY public.resource_permissions DROP CONSTRAINT IF EXISTS resource_permissions_permission_id_fkey;
ALTER TABLE IF EXISTS ONLY public.punch_records DROP CONSTRAINT IF EXISTS punch_records_work_location_id_fkey;
ALTER TABLE IF EXISTS ONLY public.punch_records DROP CONSTRAINT IF EXISTS punch_records_shift_mapping_id_fkey;
ALTER TABLE IF EXISTS ONLY public.punch_records DROP CONSTRAINT IF EXISTS punch_records_employee_id_fkey;
ALTER TABLE IF EXISTS ONLY public.punch_records DROP CONSTRAINT IF EXISTS punch_records_created_by_id_fkey;
ALTER TABLE IF EXISTS ONLY public.projects DROP CONSTRAINT IF EXISTS projects_location_id_fkey;
ALTER TABLE IF EXISTS ONLY public.locations DROP CONSTRAINT IF EXISTS locations_country_id_fkey;
ALTER TABLE IF EXISTS ONLY public.grades DROP CONSTRAINT IF EXISTS grades_parent_grade_id_fkey;
ALTER TABLE IF EXISTS ONLY public.departments DROP CONSTRAINT IF EXISTS fk_departments_parent_department_id;
ALTER TABLE IF EXISTS ONLY public.employees DROP CONSTRAINT IF EXISTS employees_work_location_id_fkey;
ALTER TABLE IF EXISTS ONLY public.employee_shift_mappings DROP CONSTRAINT IF EXISTS employee_shift_mappings_shift_id_fkey;
ALTER TABLE IF EXISTS ONLY public.employee_shift_mappings DROP CONSTRAINT IF EXISTS employee_shift_mappings_employee_id_fkey;
ALTER TABLE IF EXISTS ONLY public.employee_shift_mappings DROP CONSTRAINT IF EXISTS employee_shift_mappings_assigned_by_id_fkey;
ALTER TABLE IF EXISTS ONLY public.employee_roles DROP CONSTRAINT IF EXISTS employee_roles_role_id_fkey;
ALTER TABLE IF EXISTS ONLY public.employee_roles DROP CONSTRAINT IF EXISTS employee_roles_employee_id_fkey;
ALTER TABLE IF EXISTS ONLY public.employee_roles DROP CONSTRAINT IF EXISTS employee_roles_assigned_by_fkey;
ALTER TABLE IF EXISTS ONLY public.attendance_records DROP CONSTRAINT IF EXISTS attendance_records_shift_mapping_id_fkey;
ALTER TABLE IF EXISTS ONLY public.attendance_records DROP CONSTRAINT IF EXISTS attendance_records_employee_id_fkey;
DROP INDEX IF EXISTS public.ix_uploaded_files_uploaded_by_date;
DROP INDEX IF EXISTS public.ix_uploaded_files_processing_status;
DROP INDEX IF EXISTS public.ix_uploaded_files_hash_category;
DROP INDEX IF EXISTS public.ix_uploaded_files_hash;
DROP INDEX IF EXISTS public.ix_uploaded_files_category_active;
DROP INDEX IF EXISTS public.ix_uploaded_files_category;
DROP INDEX IF EXISTS public.ix_shifts_type_active;
DROP INDEX IF EXISTS public.ix_shifts_timing;
DROP INDEX IF EXISTS public.ix_shifts_start_time;
DROP INDEX IF EXISTS public.ix_shifts_shift_type;
DROP INDEX IF EXISTS public.ix_shifts_overnight_active;
DROP INDEX IF EXISTS public.ix_shifts_name;
DROP INDEX IF EXISTS public.ix_shifts_is_overnight;
DROP INDEX IF EXISTS public.ix_shifts_is_active;
DROP INDEX IF EXISTS public.ix_shifts_end_time;
DROP INDEX IF EXISTS public.ix_shifts_code;
DROP INDEX IF EXISTS public.ix_shift_uploads_user_date;
DROP INDEX IF EXISTS public.ix_shift_uploads_status;
DROP INDEX IF EXISTS public.ix_shift_uploads_period;
DROP INDEX IF EXISTS public.ix_roster_submissions_title;
DROP INDEX IF EXISTS public.ix_roster_submissions_submitter_status;
DROP INDEX IF EXISTS public.ix_roster_submissions_submitted_by_id;
DROP INDEX IF EXISTS public.ix_roster_submissions_status_date;
DROP INDEX IF EXISTS public.ix_roster_submissions_status;
DROP INDEX IF EXISTS public.ix_roster_submissions_roster_start_date;
DROP INDEX IF EXISTS public.ix_roster_submissions_roster_end_date;
DROP INDEX IF EXISTS public.ix_roster_submissions_is_active;
DROP INDEX IF EXISTS public.ix_roster_submissions_date_range;
DROP INDEX IF EXISTS public.ix_roster_submissions_active_date;
DROP INDEX IF EXISTS public.ix_roster_processing_logs_roster_submission_id;
DROP INDEX IF EXISTS public.ix_roster_processing_logs_logged_at;
DROP INDEX IF EXISTS public.ix_roster_processing_logs_level;
DROP INDEX IF EXISTS public.ix_roster_logs_submission_time;
DROP INDEX IF EXISTS public.ix_roster_logs_level_time;
DROP INDEX IF EXISTS public.ix_roster_entries_unique_assignment;
DROP INDEX IF EXISTS public.ix_roster_entries_submission_employee;
DROP INDEX IF EXISTS public.ix_roster_entries_shift_id;
DROP INDEX IF EXISTS public.ix_roster_entries_shift_code;
DROP INDEX IF EXISTS public.ix_roster_entries_roster_submission_id;
DROP INDEX IF EXISTS public.ix_roster_entries_roster_date;
DROP INDEX IF EXISTS public.ix_roster_entries_location_id;
DROP INDEX IF EXISTS public.ix_roster_entries_location_date;
DROP INDEX IF EXISTS public.ix_roster_entries_is_week_off;
DROP INDEX IF EXISTS public.ix_roster_entries_is_processed;
DROP INDEX IF EXISTS public.ix_roster_entries_is_holiday;
DROP INDEX IF EXISTS public.ix_roster_entries_employee_id;
DROP INDEX IF EXISTS public.ix_roster_entries_employee_date;
DROP INDEX IF EXISTS public.ix_roster_entries_effective_period;
DROP INDEX IF EXISTS public.ix_roster_entries_date_shift;
DROP INDEX IF EXISTS public.ix_roles_name;
DROP INDEX IF EXISTS public.ix_role_permission_granted;
DROP INDEX IF EXISTS public.ix_role_permission_active;
DROP INDEX IF EXISTS public.ix_resource_permission_user;
DROP INDEX IF EXISTS public.ix_resource_permission_type;
DROP INDEX IF EXISTS public.ix_punch_records_work_location_id;
DROP INDEX IF EXISTS public.ix_punch_records_shift_mapping_id;
DROP INDEX IF EXISTS public.ix_punch_records_remote_ip;
DROP INDEX IF EXISTS public.ix_punch_records_punch_status;
DROP INDEX IF EXISTS public.ix_punch_records_punch_out;
DROP INDEX IF EXISTS public.ix_punch_records_punch_in;
DROP INDEX IF EXISTS public.ix_punch_records_overtime;
DROP INDEX IF EXISTS public.ix_punch_records_location_validation_status;
DROP INDEX IF EXISTS public.ix_punch_records_location;
DROP INDEX IF EXISTS public.ix_punch_records_late_early;
DROP INDEX IF EXISTS public.ix_punch_records_is_weekend;
DROP INDEX IF EXISTS public.ix_punch_records_is_late;
DROP INDEX IF EXISTS public.ix_punch_records_is_holiday;
DROP INDEX IF EXISTS public.ix_punch_records_is_early_out;
DROP INDEX IF EXISTS public.ix_punch_records_ip_device;
DROP INDEX IF EXISTS public.ix_punch_records_holiday_weekend;
DROP INDEX IF EXISTS public.ix_punch_records_geo_validation;
DROP INDEX IF EXISTS public.ix_punch_records_employee_id;
DROP INDEX IF EXISTS public.ix_punch_records_employee_datetime;
DROP INDEX IF EXISTS public.ix_punch_records_employee_date;
DROP INDEX IF EXISTS public.ix_punch_records_device_type;
DROP INDEX IF EXISTS public.ix_punch_records_date_status;
DROP INDEX IF EXISTS public.ix_punch_records_date;
DROP INDEX IF EXISTS public.ix_punch_records_created;
DROP INDEX IF EXISTS public.ix_projects_name;
DROP INDEX IF EXISTS public.ix_permissions_name;
DROP INDEX IF EXISTS public.ix_permissions_module;
DROP INDEX IF EXISTS public.ix_permission_scope;
DROP INDEX IF EXISTS public.ix_permission_module_action;
DROP INDEX IF EXISTS public.ix_locations_name;
DROP INDEX IF EXISTS public.ix_grades_name;
DROP INDEX IF EXISTS public.ix_employee_shift_period;
DROP INDEX IF EXISTS public.ix_employee_shift_mappings_is_active;
DROP INDEX IF EXISTS public.ix_employee_shift_mappings_effective_to;
DROP INDEX IF EXISTS public.ix_employee_shift_mappings_effective_from;
DROP INDEX IF EXISTS public.ix_employee_shift_active;
DROP INDEX IF EXISTS public.ix_departments_name;
DROP INDEX IF EXISTS public.ix_countries_name;
DROP INDEX IF EXISTS public.ix_audit_logs_timestamp;
DROP INDEX IF EXISTS public.ix_audit_logs_action;
DROP INDEX IF EXISTS public.ix_audit_log_user_action;
DROP INDEX IF EXISTS public.ix_audit_log_timestamp;
DROP INDEX IF EXISTS public.ix_audit_log_resource;
DROP INDEX IF EXISTS public.ix_attendance_status_date;
DROP INDEX IF EXISTS public.ix_attendance_records_shift_mapping_id;
DROP INDEX IF EXISTS public.ix_attendance_records_is_weekend;
DROP INDEX IF EXISTS public.ix_attendance_records_is_leave;
DROP INDEX IF EXISTS public.ix_attendance_records_is_holiday;
DROP INDEX IF EXISTS public.ix_attendance_records_employee_id;
DROP INDEX IF EXISTS public.ix_attendance_records_attendance_status;
DROP INDEX IF EXISTS public.ix_attendance_records_attendance_date;
DROP INDEX IF EXISTS public.ix_attendance_hours;
DROP INDEX IF EXISTS public.ix_attendance_employee_date;
DROP INDEX IF EXISTS public.idx_employee_roles_role;
DROP INDEX IF EXISTS public.idx_employee_roles_employee;
DROP INDEX IF EXISTS public.idx_employee_roles_active;
ALTER TABLE IF EXISTS ONLY public.uploaded_files DROP CONSTRAINT IF EXISTS uploaded_files_stored_filename_key;
ALTER TABLE IF EXISTS ONLY public.uploaded_files DROP CONSTRAINT IF EXISTS uploaded_files_pkey;
ALTER TABLE IF EXISTS ONLY public.shifts DROP CONSTRAINT IF EXISTS shifts_pkey;
ALTER TABLE IF EXISTS ONLY public.shifts DROP CONSTRAINT IF EXISTS shifts_code_key;
ALTER TABLE IF EXISTS ONLY public.shift_schedule_uploads DROP CONSTRAINT IF EXISTS shift_schedule_uploads_pkey;
ALTER TABLE IF EXISTS ONLY public.roster_submissions DROP CONSTRAINT IF EXISTS roster_submissions_pkey;
ALTER TABLE IF EXISTS ONLY public.roster_processing_logs DROP CONSTRAINT IF EXISTS roster_processing_logs_pkey;
ALTER TABLE IF EXISTS ONLY public.roster_entries DROP CONSTRAINT IF EXISTS roster_entries_pkey;
ALTER TABLE IF EXISTS ONLY public.roles DROP CONSTRAINT IF EXISTS roles_pkey;
ALTER TABLE IF EXISTS ONLY public.role_permissions DROP CONSTRAINT IF EXISTS role_permissions_pkey;
ALTER TABLE IF EXISTS ONLY public.resource_permissions DROP CONSTRAINT IF EXISTS resource_permissions_pkey;
ALTER TABLE IF EXISTS ONLY public.punch_records DROP CONSTRAINT IF EXISTS punch_records_pkey;
ALTER TABLE IF EXISTS ONLY public.projects DROP CONSTRAINT IF EXISTS projects_project_code_key;
ALTER TABLE IF EXISTS ONLY public.projects DROP CONSTRAINT IF EXISTS projects_pkey;
ALTER TABLE IF EXISTS ONLY public.permissions DROP CONSTRAINT IF EXISTS permissions_pkey;
ALTER TABLE IF EXISTS ONLY public.locations DROP CONSTRAINT IF EXISTS locations_pkey;
ALTER TABLE IF EXISTS ONLY public.locations DROP CONSTRAINT IF EXISTS locations_location_code_key;
ALTER TABLE IF EXISTS ONLY public.grades DROP CONSTRAINT IF EXISTS grades_pkey;
ALTER TABLE IF EXISTS ONLY public.grades DROP CONSTRAINT IF EXISTS grades_code_key;
ALTER TABLE IF EXISTS ONLY public.employees DROP CONSTRAINT IF EXISTS employees_new_username_key;
ALTER TABLE IF EXISTS ONLY public.employees DROP CONSTRAINT IF EXISTS employees_new_pkey;
ALTER TABLE IF EXISTS ONLY public.employees DROP CONSTRAINT IF EXISTS employees_new_employee_number_key;
ALTER TABLE IF EXISTS ONLY public.employees DROP CONSTRAINT IF EXISTS employees_new_employee_id_key;
ALTER TABLE IF EXISTS ONLY public.employees DROP CONSTRAINT IF EXISTS employees_new_email_key;
ALTER TABLE IF EXISTS ONLY public.employee_shift_mappings DROP CONSTRAINT IF EXISTS employee_shift_mappings_pkey;
ALTER TABLE IF EXISTS ONLY public.employee_roles DROP CONSTRAINT IF EXISTS employee_roles_pkey;
ALTER TABLE IF EXISTS ONLY public.employee_roles DROP CONSTRAINT IF EXISTS employee_roles_employee_id_role_id_context_type_context_id_key;
ALTER TABLE IF EXISTS ONLY public.departments DROP CONSTRAINT IF EXISTS departments_pkey;
ALTER TABLE IF EXISTS ONLY public.departments DROP CONSTRAINT IF EXISTS departments_code_key;
ALTER TABLE IF EXISTS ONLY public.countries DROP CONSTRAINT IF EXISTS countries_pkey;
ALTER TABLE IF EXISTS ONLY public.countries DROP CONSTRAINT IF EXISTS countries_iso_code_3_key;
ALTER TABLE IF EXISTS ONLY public.countries DROP CONSTRAINT IF EXISTS countries_iso_code_2_key;
ALTER TABLE IF EXISTS ONLY public.audit_logs DROP CONSTRAINT IF EXISTS audit_logs_pkey;
ALTER TABLE IF EXISTS ONLY public.attendance_records DROP CONSTRAINT IF EXISTS attendance_records_pkey;
ALTER TABLE IF EXISTS ONLY public.alembic_version DROP CONSTRAINT IF EXISTS alembic_version_pkc;
ALTER TABLE IF EXISTS ONLY public.role_permissions DROP CONSTRAINT IF EXISTS _role_permission_unique;
ALTER TABLE IF EXISTS ONLY public.resource_permissions DROP CONSTRAINT IF EXISTS _resource_permission_unique;
ALTER TABLE IF EXISTS ONLY public.permissions DROP CONSTRAINT IF EXISTS _permission_unique;
DROP TABLE IF EXISTS public.uploaded_files;
DROP TABLE IF EXISTS public.shifts;
DROP TABLE IF EXISTS public.shift_schedule_uploads;
DROP TABLE IF EXISTS public.roster_submissions;
DROP TABLE IF EXISTS public.roster_processing_logs;
DROP TABLE IF EXISTS public.roster_entries;
DROP TABLE IF EXISTS public.roles;
DROP TABLE IF EXISTS public.role_permissions;
DROP TABLE IF EXISTS public.resource_permissions;
DROP TABLE IF EXISTS public.punch_records;
DROP TABLE IF EXISTS public.projects;
DROP TABLE IF EXISTS public.permissions;
DROP TABLE IF EXISTS public.locations;
DROP TABLE IF EXISTS public.grades;
DROP TABLE IF EXISTS public.employees;
DROP TABLE IF EXISTS public.employee_shift_mappings;
DROP TABLE IF EXISTS public.employee_roles;
DROP TABLE IF EXISTS public.departments;
DROP TABLE IF EXISTS public.countries;
DROP TABLE IF EXISTS public.audit_logs;
DROP TABLE IF EXISTS public.attendance_records;
DROP TABLE IF EXISTS public.alembic_version;
DROP TYPE IF EXISTS public.userstatusenum;
DROP TYPE IF EXISTS public.rosterstatus;
DROP TYPE IF EXISTS public.roletypeenum;
DROP TYPE IF EXISTS public.projectstatusenum;
DROP TYPE IF EXISTS public.permissionscopeenum;
DROP TYPE IF EXISTS public.permissionlevelenum;
DROP TYPE IF EXISTS public.moduleenum;
DROP TYPE IF EXISTS public.maritalstatusenum;
DROP TYPE IF EXISTS public.locationtypeenum;
DROP TYPE IF EXISTS public.gradelevelenum;
DROP TYPE IF EXISTS public.genderenum;
DROP TYPE IF EXISTS public.employmenttypeenum;
DROP TYPE IF EXISTS public.employeestatusenum;
DROP TYPE IF EXISTS public.contexttypeenum;
DROP TYPE IF EXISTS public.auditactionenum;
--
-- TOC entry 861 (class 1247 OID 42070)
-- Name: auditactionenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.auditactionenum AS ENUM (
    'CREATE',
    'READ',
    'UPDATE',
    'DELETE',
    'LOGIN',
    'LOGOUT',
    'PERMISSION_CHECK',
    'ROLE_ASSIGNED',
    'ROLE_REVOKED'
);


ALTER TYPE public.auditactionenum OWNER TO postgres;

--
-- TOC entry 864 (class 1247 OID 42090)
-- Name: contexttypeenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.contexttypeenum AS ENUM (
    'DEPARTMENT',
    'PROJECT',
    'LOCATION',
    'TIME_PERIOD'
);


ALTER TYPE public.contexttypeenum OWNER TO postgres;

--
-- TOC entry 885 (class 1247 OID 42328)
-- Name: employeestatusenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.employeestatusenum AS ENUM (
    'ACTIVE',
    'INACTIVE',
    'TERMINATED',
    'ON_LEAVE',
    'PROBATION'
);


ALTER TYPE public.employeestatusenum OWNER TO postgres;

--
-- TOC entry 888 (class 1247 OID 42340)
-- Name: employmenttypeenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.employmenttypeenum AS ENUM (
    'FULL_TIME',
    'PART_TIME',
    'CONTRACT',
    'INTERN',
    'CONSULTANT'
);


ALTER TYPE public.employmenttypeenum OWNER TO postgres;

--
-- TOC entry 891 (class 1247 OID 42352)
-- Name: genderenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.genderenum AS ENUM (
    'MALE',
    'FEMALE',
    'OTHER',
    'PREFER_NOT_TO_SAY'
);


ALTER TYPE public.genderenum OWNER TO postgres;

--
-- TOC entry 900 (class 1247 OID 42386)
-- Name: gradelevelenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.gradelevelenum AS ENUM (
    'TRAINEE',
    'JUNIOR',
    'SENIOR',
    'LEAD',
    'PRINCIPAL',
    'ARCHITECT',
    'DIRECTOR',
    'VP'
);


ALTER TYPE public.gradelevelenum OWNER TO postgres;

--
-- TOC entry 903 (class 1247 OID 42404)
-- Name: locationtypeenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.locationtypeenum AS ENUM (
    'HEADQUARTERS',
    'BRANCH_OFFICE',
    'REMOTE_OFFICE',
    'CLIENT_SITE',
    'HOME_OFFICE'
);


ALTER TYPE public.locationtypeenum OWNER TO postgres;

--
-- TOC entry 894 (class 1247 OID 42362)
-- Name: maritalstatusenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.maritalstatusenum AS ENUM (
    'SINGLE',
    'MARRIED',
    'DIVORCED',
    'WIDOWED',
    'OTHER'
);


ALTER TYPE public.maritalstatusenum OWNER TO postgres;

--
-- TOC entry 852 (class 1247 OID 42024)
-- Name: moduleenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.moduleenum AS ENUM (
    'LEAVES',
    'PUNCH',
    'SHIFT',
    'EMPLOYEE',
    'DEPARTMENT',
    'PROJECT',
    'REGULARIZATION',
    'COMP_OFF',
    'REPORTS',
    'SETTINGS',
    'hr',
    'finance'
);


ALTER TYPE public.moduleenum OWNER TO postgres;

--
-- TOC entry 855 (class 1247 OID 42046)
-- Name: permissionlevelenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.permissionlevelenum AS ENUM (
    'READ',
    'READ_WRITE',
    'DELETE',
    'APPROVE',
    'ADMIN'
);


ALTER TYPE public.permissionlevelenum OWNER TO postgres;

--
-- TOC entry 858 (class 1247 OID 42058)
-- Name: permissionscopeenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.permissionscopeenum AS ENUM (
    'SELF',
    'TEAM',
    'DEPARTMENT',
    'ORGANIZATION',
    'ALL'
);


ALTER TYPE public.permissionscopeenum OWNER TO postgres;

--
-- TOC entry 897 (class 1247 OID 42374)
-- Name: projectstatusenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.projectstatusenum AS ENUM (
    'ACTIVE',
    'COMPLETED',
    'ON_HOLD',
    'CANCELLED',
    'PLANNING'
);


ALTER TYPE public.projectstatusenum OWNER TO postgres;

--
-- TOC entry 849 (class 1247 OID 42006)
-- Name: roletypeenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.roletypeenum AS ENUM (
    'EMPLOYEE',
    'TEAM_LEAD',
    'MANAGER',
    'DEPARTMENT_HEAD',
    'HR',
    'HR_MANAGER',
    'ADMIN',
    'SUPER_ADMIN',
    'CUSTOM'
);


ALTER TYPE public.roletypeenum OWNER TO postgres;

--
-- TOC entry 936 (class 1247 OID 50437)
-- Name: rosterstatus; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.rosterstatus AS ENUM (
    'DRAFT',
    'SUBMITTED',
    'PROCESSING',
    'COMPLETED',
    'FAILED',
    'CANCELLED'
);


ALTER TYPE public.rosterstatus OWNER TO postgres;

--
-- TOC entry 846 (class 1247 OID 41997)
-- Name: userstatusenum; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.userstatusenum AS ENUM (
    'ACTIVE',
    'INACTIVE',
    'SUSPENDED',
    'PENDING'
);


ALTER TYPE public.userstatusenum OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 209 (class 1259 OID 41991)
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO postgres;

--
-- TOC entry 230 (class 1259 OID 50586)
-- Name: attendance_records; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.attendance_records (
    id uuid NOT NULL,
    employee_id uuid NOT NULL,
    attendance_date date NOT NULL,
    shift_mapping_id uuid,
    first_punch_in timestamp with time zone,
    last_punch_out timestamp with time zone,
    total_hours_worked numeric(5,2),
    regular_hours numeric(5,2),
    overtime_hours numeric(5,2),
    break_time_taken numeric(4,2),
    attendance_status character varying(20) NOT NULL,
    is_holiday boolean NOT NULL,
    is_weekend boolean NOT NULL,
    is_leave boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


ALTER TABLE public.attendance_records OWNER TO postgres;

--
-- TOC entry 215 (class 1259 OID 42309)
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.audit_logs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid,
    action public.auditactionenum NOT NULL,
    resource_type character varying(50),
    resource_id character varying(100),
    module public.moduleenum,
    permission_checked character varying(200),
    result character varying(20),
    details text,
    ip_address character varying(45),
    user_agent character varying(500),
    "timestamp" timestamp without time zone DEFAULT now() NOT NULL
);


ALTER TABLE public.audit_logs OWNER TO postgres;

--
-- TOC entry 216 (class 1259 OID 42415)
-- Name: countries; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.countries (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(100) NOT NULL,
    iso_code_2 character varying(2) NOT NULL,
    iso_code_3 character varying(3) NOT NULL,
    phone_code character varying(10) NOT NULL,
    currency_code character varying(3),
    currency_symbol character varying(5),
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.countries OWNER TO postgres;

--
-- TOC entry 210 (class 1259 OID 42099)
-- Name: departments; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.departments (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(200) NOT NULL,
    code character varying(20) NOT NULL,
    description text,
    parent_department_id uuid,
    department_head_id uuid,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.departments OWNER TO postgres;

--
-- TOC entry 221 (class 1259 OID 42699)
-- Name: employee_roles; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.employee_roles (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    employee_id uuid NOT NULL,
    role_id uuid NOT NULL,
    assigned_by uuid,
    assigned_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    is_active boolean DEFAULT true,
    context_type character varying(50),
    context_id character varying(100),
    effective_from timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    effective_until timestamp without time zone,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.employee_roles OWNER TO postgres;

--
-- TOC entry 225 (class 1259 OID 50329)
-- Name: employee_shift_mappings; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.employee_shift_mappings (
    id uuid NOT NULL,
    employee_id uuid NOT NULL,
    shift_id uuid NOT NULL,
    effective_from timestamp without time zone NOT NULL,
    effective_to timestamp without time zone,
    is_active boolean NOT NULL,
    is_permanent boolean NOT NULL,
    timezone character varying(50),
    assigned_by_id uuid,
    notes text,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone NOT NULL
);


ALTER TABLE public.employee_shift_mappings OWNER TO postgres;

--
-- TOC entry 220 (class 1259 OID 42634)
-- Name: employees; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.employees (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    employee_id character varying(50) NOT NULL,
    employee_number character varying(20),
    username character varying(100) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash character varying(255),
    is_password_set boolean DEFAULT false,
    password_reset_token character varying(255),
    password_reset_expires timestamp without time zone,
    last_login timestamp without time zone,
    login_attempts integer DEFAULT 0,
    is_locked boolean DEFAULT false,
    title character varying(10),
    first_name character varying(100) NOT NULL,
    middle_name character varying(100),
    last_name character varying(100) NOT NULL,
    suffix character varying(10),
    preferred_name character varying(100),
    personal_email character varying(255),
    phone character varying(20),
    mobile character varying(20),
    emergency_contact_name character varying(200),
    emergency_contact_phone character varying(20),
    emergency_contact_relation character varying(50),
    date_of_birth date,
    gender character varying(20),
    marital_status character varying(20),
    nationality character varying(100),
    date_joined date NOT NULL,
    date_of_confirmation date,
    employment_type character varying(20) DEFAULT 'FULL_TIME'::character varying,
    status character varying(20) DEFAULT 'ACTIVE'::character varying,
    termination_date date,
    termination_reason text,
    notice_period_days integer DEFAULT 30,
    department_id uuid,
    grade_id uuid,
    base_location_id uuid,
    current_project_id uuid,
    manager_l1_id uuid,
    manager_l2_id uuid,
    hr_partner_id uuid,
    job_title character varying(200),
    job_description text,
    skills text,
    certifications text,
    is_remote_eligible boolean DEFAULT false,
    work_from_home_days integer DEFAULT 0,
    is_active boolean DEFAULT true,
    is_admin boolean DEFAULT false,
    is_hr boolean DEFAULT false,
    is_manager boolean DEFAULT false,
    is_finance boolean DEFAULT false,
    is_system_user boolean DEFAULT true,
    bio text,
    profile_picture_url character varying(500),
    linkedin_url character varying(500),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    created_by uuid,
    work_location_id uuid
);


ALTER TABLE public.employees OWNER TO postgres;

--
-- TOC entry 218 (class 1259 OID 42448)
-- Name: grades; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.grades (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(100) NOT NULL,
    code character varying(20) NOT NULL,
    level public.gradelevelenum NOT NULL,
    description text,
    min_salary numeric(15,2),
    max_salary numeric(15,2),
    currency character varying(3) DEFAULT 'USD'::character varying,
    parent_grade_id uuid,
    sort_order integer DEFAULT 0 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.grades OWNER TO postgres;

--
-- TOC entry 217 (class 1259 OID 42429)
-- Name: locations; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.locations (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(200) NOT NULL,
    location_code character varying(20) NOT NULL,
    location_type public.locationtypeenum NOT NULL,
    address_line1 character varying(255) NOT NULL,
    address_line2 character varying(255),
    city character varying(100) NOT NULL,
    state character varying(100) NOT NULL,
    postal_code character varying(20) NOT NULL,
    country_id uuid NOT NULL,
    latitude numeric(10,8),
    longitude numeric(11,8),
    phone character varying(20),
    email character varying(255),
    timezone character varying(50),
    is_active boolean DEFAULT true NOT NULL,
    capacity integer,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.locations OWNER TO postgres;

--
-- TOC entry 212 (class 1259 OID 42188)
-- Name: permissions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.permissions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(100) NOT NULL,
    display_name character varying(200) NOT NULL,
    description text,
    module public.moduleenum NOT NULL,
    action public.permissionlevelenum NOT NULL,
    scope public.permissionscopeenum NOT NULL,
    resource_type character varying(50),
    resource_id character varying(100),
    is_system_permission boolean DEFAULT false NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.permissions OWNER TO postgres;

--
-- TOC entry 219 (class 1259 OID 42469)
-- Name: projects; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.projects (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(255) NOT NULL,
    project_code character varying(50) NOT NULL,
    description text,
    client_name character varying(255) NOT NULL,
    client_contact_email character varying(255),
    client_contact_phone character varying(20),
    domain character varying(100),
    start_date date NOT NULL,
    planned_end_date date,
    actual_end_date date,
    project_manager_id uuid,
    technical_lead_id uuid,
    presales_id uuid,
    sales_id uuid,
    delivery_head_id uuid,
    location_id uuid,
    status public.projectstatusenum DEFAULT 'PLANNING'::public.projectstatusenum NOT NULL,
    sow_document_url character varying(500),
    contract_value numeric(15,2),
    currency character varying(3) DEFAULT 'USD'::character varying NOT NULL,
    planned_team_size integer,
    current_team_size integer DEFAULT 0 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    is_billable boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.projects OWNER TO postgres;

--
-- TOC entry 229 (class 1259 OID 50535)
-- Name: punch_records; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.punch_records (
    punch_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    shift_mapping_id uuid,
    lat numeric(10,8),
    long numeric(11,8),
    remote_ip inet,
    date date NOT NULL,
    punch_in timestamp with time zone,
    punch_out timestamp with time zone,
    total_hours numeric(5,2),
    expected_lat numeric(10,8),
    expected_long numeric(11,8),
    location_validation_status character varying(20),
    distance_from_office numeric(8,2),
    geo_fence_radius numeric(8,2),
    work_location_id uuid,
    device_type character varying(20),
    device_info text,
    punch_status character varying(20) NOT NULL,
    validation_notes text,
    regular_hours numeric(5,2),
    overtime_hours numeric(5,2),
    break_time_taken numeric(4,2),
    is_late boolean NOT NULL,
    is_early_out boolean NOT NULL,
    is_holiday boolean NOT NULL,
    is_weekend boolean NOT NULL,
    audit_log json,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    created_by_id uuid
);


ALTER TABLE public.punch_records OWNER TO postgres;

--
-- TOC entry 214 (class 1259 OID 42278)
-- Name: resource_permissions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.resource_permissions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    permission_id uuid NOT NULL,
    resource_type character varying(50) NOT NULL,
    resource_id character varying(100) NOT NULL,
    is_granted boolean DEFAULT true NOT NULL,
    conditions text,
    effective_from timestamp without time zone,
    effective_to timestamp without time zone,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.resource_permissions OWNER TO postgres;

--
-- TOC entry 213 (class 1259 OID 42246)
-- Name: role_permissions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.role_permissions (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    role_id uuid NOT NULL,
    permission_id uuid NOT NULL,
    is_granted boolean DEFAULT true NOT NULL,
    is_inherited boolean DEFAULT false NOT NULL,
    context_restrictions text,
    effective_from timestamp without time zone,
    effective_to timestamp without time zone,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.role_permissions OWNER TO postgres;

--
-- TOC entry 211 (class 1259 OID 42163)
-- Name: roles; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.roles (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(100) NOT NULL,
    display_name character varying(200) NOT NULL,
    description text,
    role_type public.roletypeenum NOT NULL,
    parent_role_id uuid,
    is_system_role boolean DEFAULT false NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.roles OWNER TO postgres;

--
-- TOC entry 227 (class 1259 OID 50476)
-- Name: roster_entries; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.roster_entries (
    id uuid NOT NULL,
    roster_submission_id uuid NOT NULL,
    employee_id uuid NOT NULL,
    shift_id uuid,
    location_id uuid,
    roster_date date NOT NULL,
    shift_code character varying(20),
    original_data json,
    is_processed boolean NOT NULL,
    processing_error text,
    effective_from date NOT NULL,
    effective_to date,
    is_week_off boolean NOT NULL,
    is_holiday boolean NOT NULL,
    is_manual_override boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);


ALTER TABLE public.roster_entries OWNER TO postgres;

--
-- TOC entry 228 (class 1259 OID 50518)
-- Name: roster_processing_logs; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.roster_processing_logs (
    id uuid NOT NULL,
    roster_submission_id uuid NOT NULL,
    step character varying(100) NOT NULL,
    message text NOT NULL,
    level character varying(20) NOT NULL,
    context_data json,
    logged_at timestamp with time zone NOT NULL
);


ALTER TABLE public.roster_processing_logs OWNER TO postgres;

--
-- TOC entry 226 (class 1259 OID 50449)
-- Name: roster_submissions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.roster_submissions (
    id uuid NOT NULL,
    title character varying(200) NOT NULL,
    description text,
    roster_start_date date NOT NULL,
    roster_end_date date NOT NULL,
    original_filename character varying(255),
    file_size integer,
    total_rows integer NOT NULL,
    total_employees integer NOT NULL,
    status public.rosterstatus NOT NULL,
    validation_errors json,
    processing_logs json,
    successful_entries integer NOT NULL,
    failed_entries integer NOT NULL,
    week_off_config json,
    submitted_by_id uuid NOT NULL,
    submitted_at timestamp with time zone NOT NULL,
    processed_by_id uuid,
    processed_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    is_active boolean NOT NULL
);


ALTER TABLE public.roster_submissions OWNER TO postgres;

--
-- TOC entry 223 (class 1259 OID 49348)
-- Name: shift_schedule_uploads; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.shift_schedule_uploads (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    file_id uuid NOT NULL,
    schedule_month integer,
    schedule_year integer,
    schedule_period character varying(50),
    total_employees integer,
    total_assignments integer,
    successful_assignments integer,
    failed_assignments integer,
    validation_errors text,
    validation_warnings text,
    import_status character varying(50) DEFAULT 'pending'::character varying,
    import_started_at timestamp without time zone,
    import_completed_at timestamp without time zone,
    import_error text,
    uploaded_by uuid NOT NULL,
    processed_by uuid,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now()
);


ALTER TABLE public.shift_schedule_uploads OWNER TO postgres;

--
-- TOC entry 224 (class 1259 OID 50099)
-- Name: shifts; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.shifts (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    name character varying(100) NOT NULL,
    code character varying(20),
    description text,
    start_time time without time zone NOT NULL,
    duration_hours double precision NOT NULL,
    end_time time without time zone,
    is_overnight boolean DEFAULT false,
    is_active boolean DEFAULT true,
    is_default boolean DEFAULT false,
    break_duration_minutes integer DEFAULT 0,
    meal_break_duration_minutes integer DEFAULT 0,
    shift_type character varying(50),
    color_code character varying(7) DEFAULT '#3498db'::character varying,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    created_by_id uuid,
    updated_by_id uuid
);


ALTER TABLE public.shifts OWNER TO postgres;

--
-- TOC entry 222 (class 1259 OID 49311)
-- Name: uploaded_files; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.uploaded_files (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    original_filename character varying(255) NOT NULL,
    stored_filename character varying(255) NOT NULL,
    file_hash character varying(64) NOT NULL,
    file_path character varying(500) NOT NULL,
    relative_path character varying(500) NOT NULL,
    category character varying(50) NOT NULL,
    mime_type character varying(100) NOT NULL,
    file_extension character varying(10) NOT NULL,
    size_bytes integer NOT NULL,
    size_mb double precision NOT NULL,
    uploaded_by uuid,
    uploaded_at timestamp without time zone DEFAULT now() NOT NULL,
    is_valid boolean DEFAULT true,
    is_processed boolean DEFAULT false,
    processing_status character varying(50),
    processing_error text,
    processed_at timestamp without time zone,
    processed_by uuid,
    is_active boolean DEFAULT true,
    deleted_at timestamp without time zone,
    deleted_by uuid,
    deletion_reason text,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    file_metadata text
);


ALTER TABLE public.uploaded_files OWNER TO postgres;

--
-- TOC entry 3436 (class 2606 OID 42203)
-- Name: permissions _permission_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT _permission_unique UNIQUE (module, action, scope, resource_type, resource_id);


--
-- TOC entry 3450 (class 2606 OID 42291)
-- Name: resource_permissions _resource_permission_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT _resource_permission_unique UNIQUE (user_id, permission_id, resource_type, resource_id);


--
-- TOC entry 3444 (class 2606 OID 42260)
-- Name: role_permissions _role_permission_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT _role_permission_unique UNIQUE (role_id, permission_id);


--
-- TOC entry 3426 (class 2606 OID 41995)
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- TOC entry 3600 (class 2606 OID 50590)
-- Name: attendance_records attendance_records_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT attendance_records_pkey PRIMARY KEY (id);


--
-- TOC entry 3456 (class 2606 OID 42317)
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- TOC entry 3463 (class 2606 OID 42425)
-- Name: countries countries_iso_code_2_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_iso_code_2_key UNIQUE (iso_code_2);


--
-- TOC entry 3465 (class 2606 OID 42427)
-- Name: countries countries_iso_code_3_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_iso_code_3_key UNIQUE (iso_code_3);


--
-- TOC entry 3467 (class 2606 OID 42423)
-- Name: countries countries_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_pkey PRIMARY KEY (id);


--
-- TOC entry 3428 (class 2606 OID 42111)
-- Name: departments departments_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_code_key UNIQUE (code);


--
-- TOC entry 3430 (class 2606 OID 42109)
-- Name: departments departments_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_pkey PRIMARY KEY (id);


--
-- TOC entry 3495 (class 2606 OID 42711)
-- Name: employee_roles employee_roles_employee_id_role_id_context_type_context_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_roles
    ADD CONSTRAINT employee_roles_employee_id_role_id_context_type_context_id_key UNIQUE (employee_id, role_id, context_type, context_id);


--
-- TOC entry 3497 (class 2606 OID 42709)
-- Name: employee_roles employee_roles_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_roles
    ADD CONSTRAINT employee_roles_pkey PRIMARY KEY (id);


--
-- TOC entry 3531 (class 2606 OID 50335)
-- Name: employee_shift_mappings employee_shift_mappings_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_shift_mappings
    ADD CONSTRAINT employee_shift_mappings_pkey PRIMARY KEY (id);


--
-- TOC entry 3485 (class 2606 OID 42665)
-- Name: employees employees_new_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_new_email_key UNIQUE (email);


--
-- TOC entry 3487 (class 2606 OID 42659)
-- Name: employees employees_new_employee_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_new_employee_id_key UNIQUE (employee_id);


--
-- TOC entry 3489 (class 2606 OID 42661)
-- Name: employees employees_new_employee_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_new_employee_number_key UNIQUE (employee_number);


--
-- TOC entry 3491 (class 2606 OID 42657)
-- Name: employees employees_new_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_new_pkey PRIMARY KEY (id);


--
-- TOC entry 3493 (class 2606 OID 42663)
-- Name: employees employees_new_username_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_new_username_key UNIQUE (username);


--
-- TOC entry 3475 (class 2606 OID 42462)
-- Name: grades grades_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT grades_code_key UNIQUE (code);


--
-- TOC entry 3477 (class 2606 OID 42460)
-- Name: grades grades_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT grades_pkey PRIMARY KEY (id);


--
-- TOC entry 3471 (class 2606 OID 42441)
-- Name: locations locations_location_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_location_code_key UNIQUE (location_code);


--
-- TOC entry 3473 (class 2606 OID 42439)
-- Name: locations locations_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_pkey PRIMARY KEY (id);


--
-- TOC entry 3442 (class 2606 OID 42199)
-- Name: permissions permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_pkey PRIMARY KEY (id);


--
-- TOC entry 3481 (class 2606 OID 42483)
-- Name: projects projects_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_pkey PRIMARY KEY (id);


--
-- TOC entry 3483 (class 2606 OID 42485)
-- Name: projects projects_project_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_project_code_key UNIQUE (project_code);


--
-- TOC entry 3598 (class 2606 OID 50541)
-- Name: punch_records punch_records_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.punch_records
    ADD CONSTRAINT punch_records_pkey PRIMARY KEY (punch_id);


--
-- TOC entry 3454 (class 2606 OID 42289)
-- Name: resource_permissions resource_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT resource_permissions_pkey PRIMARY KEY (id);


--
-- TOC entry 3448 (class 2606 OID 42258)
-- Name: role_permissions role_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_pkey PRIMARY KEY (id);


--
-- TOC entry 3434 (class 2606 OID 42174)
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (id);


--
-- TOC entry 3565 (class 2606 OID 50482)
-- Name: roster_entries roster_entries_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_entries
    ADD CONSTRAINT roster_entries_pkey PRIMARY KEY (id);


--
-- TOC entry 3572 (class 2606 OID 50524)
-- Name: roster_processing_logs roster_processing_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_processing_logs
    ADD CONSTRAINT roster_processing_logs_pkey PRIMARY KEY (id);


--
-- TOC entry 3548 (class 2606 OID 50455)
-- Name: roster_submissions roster_submissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_submissions
    ADD CONSTRAINT roster_submissions_pkey PRIMARY KEY (id);


--
-- TOC entry 3515 (class 2606 OID 49358)
-- Name: shift_schedule_uploads shift_schedule_uploads_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shift_schedule_uploads
    ADD CONSTRAINT shift_schedule_uploads_pkey PRIMARY KEY (id);


--
-- TOC entry 3527 (class 2606 OID 50116)
-- Name: shifts shifts_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_code_key UNIQUE (code);


--
-- TOC entry 3529 (class 2606 OID 50114)
-- Name: shifts shifts_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_pkey PRIMARY KEY (id);


--
-- TOC entry 3508 (class 2606 OID 49324)
-- Name: uploaded_files uploaded_files_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.uploaded_files
    ADD CONSTRAINT uploaded_files_pkey PRIMARY KEY (id);


--
-- TOC entry 3510 (class 2606 OID 49326)
-- Name: uploaded_files uploaded_files_stored_filename_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.uploaded_files
    ADD CONSTRAINT uploaded_files_stored_filename_key UNIQUE (stored_filename);


--
-- TOC entry 3498 (class 1259 OID 42729)
-- Name: idx_employee_roles_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX idx_employee_roles_active ON public.employee_roles USING btree (is_active);


--
-- TOC entry 3499 (class 1259 OID 42727)
-- Name: idx_employee_roles_employee; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX idx_employee_roles_employee ON public.employee_roles USING btree (employee_id);


--
-- TOC entry 3500 (class 1259 OID 42728)
-- Name: idx_employee_roles_role; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX idx_employee_roles_role ON public.employee_roles USING btree (role_id);


--
-- TOC entry 3601 (class 1259 OID 50607)
-- Name: ix_attendance_employee_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_attendance_employee_date ON public.attendance_records USING btree (employee_id, attendance_date);


--
-- TOC entry 3602 (class 1259 OID 50606)
-- Name: ix_attendance_hours; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_hours ON public.attendance_records USING btree (total_hours_worked, overtime_hours);


--
-- TOC entry 3603 (class 1259 OID 50605)
-- Name: ix_attendance_records_attendance_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_attendance_date ON public.attendance_records USING btree (attendance_date);


--
-- TOC entry 3604 (class 1259 OID 50601)
-- Name: ix_attendance_records_attendance_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_attendance_status ON public.attendance_records USING btree (attendance_status);


--
-- TOC entry 3605 (class 1259 OID 50609)
-- Name: ix_attendance_records_employee_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_employee_id ON public.attendance_records USING btree (employee_id);


--
-- TOC entry 3606 (class 1259 OID 50608)
-- Name: ix_attendance_records_is_holiday; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_is_holiday ON public.attendance_records USING btree (is_holiday);


--
-- TOC entry 3607 (class 1259 OID 50610)
-- Name: ix_attendance_records_is_leave; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_is_leave ON public.attendance_records USING btree (is_leave);


--
-- TOC entry 3608 (class 1259 OID 50604)
-- Name: ix_attendance_records_is_weekend; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_is_weekend ON public.attendance_records USING btree (is_weekend);


--
-- TOC entry 3609 (class 1259 OID 50602)
-- Name: ix_attendance_records_shift_mapping_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_records_shift_mapping_id ON public.attendance_records USING btree (shift_mapping_id);


--
-- TOC entry 3610 (class 1259 OID 50603)
-- Name: ix_attendance_status_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_attendance_status_date ON public.attendance_records USING btree (attendance_status, attendance_date);


--
-- TOC entry 3457 (class 1259 OID 42326)
-- Name: ix_audit_log_resource; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_log_resource ON public.audit_logs USING btree (resource_type, resource_id);


--
-- TOC entry 3458 (class 1259 OID 42617)
-- Name: ix_audit_log_timestamp; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_log_timestamp ON public.audit_logs USING btree ("timestamp");


--
-- TOC entry 3459 (class 1259 OID 42325)
-- Name: ix_audit_log_user_action; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_log_user_action ON public.audit_logs USING btree (user_id, action);


--
-- TOC entry 3460 (class 1259 OID 42323)
-- Name: ix_audit_logs_action; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_logs_action ON public.audit_logs USING btree (action);


--
-- TOC entry 3461 (class 1259 OID 42324)
-- Name: ix_audit_logs_timestamp; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_logs_timestamp ON public.audit_logs USING btree ("timestamp");


--
-- TOC entry 3468 (class 1259 OID 42428)
-- Name: ix_countries_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_countries_name ON public.countries USING btree (name);


--
-- TOC entry 3431 (class 1259 OID 42112)
-- Name: ix_departments_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_departments_name ON public.departments USING btree (name);


--
-- TOC entry 3532 (class 1259 OID 50351)
-- Name: ix_employee_shift_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_shift_active ON public.employee_shift_mappings USING btree (employee_id, is_active, effective_from);


--
-- TOC entry 3533 (class 1259 OID 50355)
-- Name: ix_employee_shift_mappings_effective_from; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_shift_mappings_effective_from ON public.employee_shift_mappings USING btree (effective_from);


--
-- TOC entry 3534 (class 1259 OID 50354)
-- Name: ix_employee_shift_mappings_effective_to; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_shift_mappings_effective_to ON public.employee_shift_mappings USING btree (effective_to);


--
-- TOC entry 3535 (class 1259 OID 50352)
-- Name: ix_employee_shift_mappings_is_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_shift_mappings_is_active ON public.employee_shift_mappings USING btree (is_active);


--
-- TOC entry 3536 (class 1259 OID 50353)
-- Name: ix_employee_shift_period; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_shift_period ON public.employee_shift_mappings USING btree (employee_id, effective_from, effective_to);


--
-- TOC entry 3478 (class 1259 OID 42468)
-- Name: ix_grades_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_grades_name ON public.grades USING btree (name);


--
-- TOC entry 3469 (class 1259 OID 42447)
-- Name: ix_locations_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_locations_name ON public.locations USING btree (name);


--
-- TOC entry 3437 (class 1259 OID 42211)
-- Name: ix_permission_module_action; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permission_module_action ON public.permissions USING btree (module, action);


--
-- TOC entry 3438 (class 1259 OID 42212)
-- Name: ix_permission_scope; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permission_scope ON public.permissions USING btree (scope);


--
-- TOC entry 3439 (class 1259 OID 42210)
-- Name: ix_permissions_module; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permissions_module ON public.permissions USING btree (module);


--
-- TOC entry 3440 (class 1259 OID 42629)
-- Name: ix_permissions_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_permissions_name ON public.permissions USING btree (name);


--
-- TOC entry 3479 (class 1259 OID 42491)
-- Name: ix_projects_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_projects_name ON public.projects USING btree (name);


--
-- TOC entry 3573 (class 1259 OID 50580)
-- Name: ix_punch_records_created; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_created ON public.punch_records USING btree (created_at, created_by_id);


--
-- TOC entry 3574 (class 1259 OID 50584)
-- Name: ix_punch_records_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_date ON public.punch_records USING btree (date);


--
-- TOC entry 3575 (class 1259 OID 50562)
-- Name: ix_punch_records_date_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_date_status ON public.punch_records USING btree (date, punch_status);


--
-- TOC entry 3576 (class 1259 OID 50583)
-- Name: ix_punch_records_device_type; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_device_type ON public.punch_records USING btree (device_type);


--
-- TOC entry 3577 (class 1259 OID 50581)
-- Name: ix_punch_records_employee_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_employee_date ON public.punch_records USING btree (employee_id, date);


--
-- TOC entry 3578 (class 1259 OID 50563)
-- Name: ix_punch_records_employee_datetime; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_employee_datetime ON public.punch_records USING btree (employee_id, punch_in, punch_out);


--
-- TOC entry 3579 (class 1259 OID 50573)
-- Name: ix_punch_records_employee_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_employee_id ON public.punch_records USING btree (employee_id);


--
-- TOC entry 3580 (class 1259 OID 50567)
-- Name: ix_punch_records_geo_validation; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_geo_validation ON public.punch_records USING btree (location_validation_status, work_location_id);


--
-- TOC entry 3581 (class 1259 OID 50576)
-- Name: ix_punch_records_holiday_weekend; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_holiday_weekend ON public.punch_records USING btree (is_holiday, is_weekend, date);


--
-- TOC entry 3582 (class 1259 OID 50577)
-- Name: ix_punch_records_ip_device; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_ip_device ON public.punch_records USING btree (remote_ip, device_type);


--
-- TOC entry 3583 (class 1259 OID 50570)
-- Name: ix_punch_records_is_early_out; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_is_early_out ON public.punch_records USING btree (is_early_out);


--
-- TOC entry 3584 (class 1259 OID 50575)
-- Name: ix_punch_records_is_holiday; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_is_holiday ON public.punch_records USING btree (is_holiday);


--
-- TOC entry 3585 (class 1259 OID 50565)
-- Name: ix_punch_records_is_late; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_is_late ON public.punch_records USING btree (is_late);


--
-- TOC entry 3586 (class 1259 OID 50579)
-- Name: ix_punch_records_is_weekend; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_is_weekend ON public.punch_records USING btree (is_weekend);


--
-- TOC entry 3587 (class 1259 OID 50571)
-- Name: ix_punch_records_late_early; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_late_early ON public.punch_records USING btree (is_late, is_early_out, date);


--
-- TOC entry 3588 (class 1259 OID 50566)
-- Name: ix_punch_records_location; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_location ON public.punch_records USING btree (lat, long);


--
-- TOC entry 3589 (class 1259 OID 50574)
-- Name: ix_punch_records_location_validation_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_location_validation_status ON public.punch_records USING btree (location_validation_status);


--
-- TOC entry 3590 (class 1259 OID 50572)
-- Name: ix_punch_records_overtime; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_overtime ON public.punch_records USING btree (overtime_hours, date);


--
-- TOC entry 3591 (class 1259 OID 50564)
-- Name: ix_punch_records_punch_in; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_punch_in ON public.punch_records USING btree (punch_in);


--
-- TOC entry 3592 (class 1259 OID 50569)
-- Name: ix_punch_records_punch_out; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_punch_out ON public.punch_records USING btree (punch_out);


--
-- TOC entry 3593 (class 1259 OID 50585)
-- Name: ix_punch_records_punch_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_punch_status ON public.punch_records USING btree (punch_status);


--
-- TOC entry 3594 (class 1259 OID 50582)
-- Name: ix_punch_records_remote_ip; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_remote_ip ON public.punch_records USING btree (remote_ip);


--
-- TOC entry 3595 (class 1259 OID 50568)
-- Name: ix_punch_records_shift_mapping_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_shift_mapping_id ON public.punch_records USING btree (shift_mapping_id);


--
-- TOC entry 3596 (class 1259 OID 50578)
-- Name: ix_punch_records_work_location_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_punch_records_work_location_id ON public.punch_records USING btree (work_location_id);


--
-- TOC entry 3451 (class 1259 OID 42307)
-- Name: ix_resource_permission_type; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_resource_permission_type ON public.resource_permissions USING btree (resource_type, resource_id);


--
-- TOC entry 3452 (class 1259 OID 42308)
-- Name: ix_resource_permission_user; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_resource_permission_user ON public.resource_permissions USING btree (user_id, is_active);


--
-- TOC entry 3445 (class 1259 OID 42276)
-- Name: ix_role_permission_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_role_permission_active ON public.role_permissions USING btree (role_id, is_active);


--
-- TOC entry 3446 (class 1259 OID 42277)
-- Name: ix_role_permission_granted; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_role_permission_granted ON public.role_permissions USING btree (is_granted);


--
-- TOC entry 3432 (class 1259 OID 42630)
-- Name: ix_roles_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_roles_name ON public.roles USING btree (name);


--
-- TOC entry 3549 (class 1259 OID 50506)
-- Name: ix_roster_entries_date_shift; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_date_shift ON public.roster_entries USING btree (roster_date, shift_id);


--
-- TOC entry 3550 (class 1259 OID 50512)
-- Name: ix_roster_entries_effective_period; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_effective_period ON public.roster_entries USING btree (effective_from, effective_to);


--
-- TOC entry 3551 (class 1259 OID 50514)
-- Name: ix_roster_entries_employee_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_employee_date ON public.roster_entries USING btree (employee_id, roster_date);


--
-- TOC entry 3552 (class 1259 OID 50509)
-- Name: ix_roster_entries_employee_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_employee_id ON public.roster_entries USING btree (employee_id);


--
-- TOC entry 3553 (class 1259 OID 50516)
-- Name: ix_roster_entries_is_holiday; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_is_holiday ON public.roster_entries USING btree (is_holiday);


--
-- TOC entry 3554 (class 1259 OID 50513)
-- Name: ix_roster_entries_is_processed; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_is_processed ON public.roster_entries USING btree (is_processed);


--
-- TOC entry 3555 (class 1259 OID 50507)
-- Name: ix_roster_entries_is_week_off; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_is_week_off ON public.roster_entries USING btree (is_week_off);


--
-- TOC entry 3556 (class 1259 OID 50515)
-- Name: ix_roster_entries_location_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_location_date ON public.roster_entries USING btree (location_id, roster_date);


--
-- TOC entry 3557 (class 1259 OID 50510)
-- Name: ix_roster_entries_location_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_location_id ON public.roster_entries USING btree (location_id);


--
-- TOC entry 3558 (class 1259 OID 50508)
-- Name: ix_roster_entries_roster_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_roster_date ON public.roster_entries USING btree (roster_date);


--
-- TOC entry 3559 (class 1259 OID 50517)
-- Name: ix_roster_entries_roster_submission_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_roster_submission_id ON public.roster_entries USING btree (roster_submission_id);


--
-- TOC entry 3560 (class 1259 OID 50503)
-- Name: ix_roster_entries_shift_code; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_shift_code ON public.roster_entries USING btree (shift_code);


--
-- TOC entry 3561 (class 1259 OID 50511)
-- Name: ix_roster_entries_shift_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_shift_id ON public.roster_entries USING btree (shift_id);


--
-- TOC entry 3562 (class 1259 OID 50504)
-- Name: ix_roster_entries_submission_employee; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_entries_submission_employee ON public.roster_entries USING btree (roster_submission_id, employee_id);


--
-- TOC entry 3563 (class 1259 OID 50505)
-- Name: ix_roster_entries_unique_assignment; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_roster_entries_unique_assignment ON public.roster_entries USING btree (employee_id, roster_date, roster_submission_id);


--
-- TOC entry 3566 (class 1259 OID 50678)
-- Name: ix_roster_logs_level_time; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_logs_level_time ON public.roster_processing_logs USING btree (level, logged_at);


--
-- TOC entry 3567 (class 1259 OID 50680)
-- Name: ix_roster_logs_submission_time; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_logs_submission_time ON public.roster_processing_logs USING btree (roster_submission_id, logged_at);


--
-- TOC entry 3568 (class 1259 OID 50532)
-- Name: ix_roster_processing_logs_level; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_processing_logs_level ON public.roster_processing_logs USING btree (level);


--
-- TOC entry 3569 (class 1259 OID 50679)
-- Name: ix_roster_processing_logs_logged_at; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_processing_logs_logged_at ON public.roster_processing_logs USING btree (logged_at);


--
-- TOC entry 3570 (class 1259 OID 50534)
-- Name: ix_roster_processing_logs_roster_submission_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_processing_logs_roster_submission_id ON public.roster_processing_logs USING btree (roster_submission_id);


--
-- TOC entry 3537 (class 1259 OID 50612)
-- Name: ix_roster_submissions_active_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_active_date ON public.roster_submissions USING btree (is_active, submitted_at);


--
-- TOC entry 3538 (class 1259 OID 50468)
-- Name: ix_roster_submissions_date_range; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_date_range ON public.roster_submissions USING btree (roster_start_date, roster_end_date);


--
-- TOC entry 3539 (class 1259 OID 50467)
-- Name: ix_roster_submissions_is_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_is_active ON public.roster_submissions USING btree (is_active);


--
-- TOC entry 3540 (class 1259 OID 50474)
-- Name: ix_roster_submissions_roster_end_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_roster_end_date ON public.roster_submissions USING btree (roster_end_date);


--
-- TOC entry 3541 (class 1259 OID 50470)
-- Name: ix_roster_submissions_roster_start_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_roster_start_date ON public.roster_submissions USING btree (roster_start_date);


--
-- TOC entry 3542 (class 1259 OID 50471)
-- Name: ix_roster_submissions_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_status ON public.roster_submissions USING btree (status);


--
-- TOC entry 3543 (class 1259 OID 50611)
-- Name: ix_roster_submissions_status_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_status_date ON public.roster_submissions USING btree (status, submitted_at);


--
-- TOC entry 3544 (class 1259 OID 50469)
-- Name: ix_roster_submissions_submitted_by_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_submitted_by_id ON public.roster_submissions USING btree (submitted_by_id);


--
-- TOC entry 3545 (class 1259 OID 50472)
-- Name: ix_roster_submissions_submitter_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_submitter_status ON public.roster_submissions USING btree (submitted_by_id, status);


--
-- TOC entry 3546 (class 1259 OID 50475)
-- Name: ix_roster_submissions_title; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roster_submissions_title ON public.roster_submissions USING btree (title);


--
-- TOC entry 3511 (class 1259 OID 49374)
-- Name: ix_shift_uploads_period; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shift_uploads_period ON public.shift_schedule_uploads USING btree (schedule_year, schedule_month);


--
-- TOC entry 3512 (class 1259 OID 49375)
-- Name: ix_shift_uploads_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shift_uploads_status ON public.shift_schedule_uploads USING btree (import_status);


--
-- TOC entry 3513 (class 1259 OID 49376)
-- Name: ix_shift_uploads_user_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shift_uploads_user_date ON public.shift_schedule_uploads USING btree (uploaded_by, created_at);


--
-- TOC entry 3516 (class 1259 OID 50128)
-- Name: ix_shifts_code; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_code ON public.shifts USING btree (code);


--
-- TOC entry 3517 (class 1259 OID 50130)
-- Name: ix_shifts_end_time; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_end_time ON public.shifts USING btree (end_time);


--
-- TOC entry 3518 (class 1259 OID 50131)
-- Name: ix_shifts_is_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_is_active ON public.shifts USING btree (is_active);


--
-- TOC entry 3519 (class 1259 OID 50132)
-- Name: ix_shifts_is_overnight; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_is_overnight ON public.shifts USING btree (is_overnight);


--
-- TOC entry 3520 (class 1259 OID 50127)
-- Name: ix_shifts_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_name ON public.shifts USING btree (name);


--
-- TOC entry 3521 (class 1259 OID 50136)
-- Name: ix_shifts_overnight_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_overnight_active ON public.shifts USING btree (is_overnight, is_active);


--
-- TOC entry 3522 (class 1259 OID 50133)
-- Name: ix_shifts_shift_type; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_shift_type ON public.shifts USING btree (shift_type);


--
-- TOC entry 3523 (class 1259 OID 50129)
-- Name: ix_shifts_start_time; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_start_time ON public.shifts USING btree (start_time);


--
-- TOC entry 3524 (class 1259 OID 50134)
-- Name: ix_shifts_timing; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_timing ON public.shifts USING btree (start_time, duration_hours);


--
-- TOC entry 3525 (class 1259 OID 50135)
-- Name: ix_shifts_type_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_shifts_type_active ON public.shifts USING btree (shift_type, is_active);


--
-- TOC entry 3501 (class 1259 OID 49343)
-- Name: ix_uploaded_files_category; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_files_category ON public.uploaded_files USING btree (category);


--
-- TOC entry 3502 (class 1259 OID 49344)
-- Name: ix_uploaded_files_category_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_files_category_active ON public.uploaded_files USING btree (category, is_active);


--
-- TOC entry 3503 (class 1259 OID 49342)
-- Name: ix_uploaded_files_hash; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_files_hash ON public.uploaded_files USING btree (file_hash);


--
-- TOC entry 3504 (class 1259 OID 49347)
-- Name: ix_uploaded_files_hash_category; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_files_hash_category ON public.uploaded_files USING btree (file_hash, category);


--
-- TOC entry 3505 (class 1259 OID 49346)
-- Name: ix_uploaded_files_processing_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_files_processing_status ON public.uploaded_files USING btree (processing_status);


--
-- TOC entry 3506 (class 1259 OID 49345)
-- Name: ix_uploaded_files_uploaded_by_date; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_uploaded_files_uploaded_by_date ON public.uploaded_files USING btree (uploaded_by, uploaded_at);


--
-- TOC entry 3645 (class 2606 OID 50591)
-- Name: attendance_records attendance_records_employee_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT attendance_records_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES public.employees(id);


--
-- TOC entry 3646 (class 2606 OID 50596)
-- Name: attendance_records attendance_records_shift_mapping_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.attendance_records
    ADD CONSTRAINT attendance_records_shift_mapping_id_fkey FOREIGN KEY (shift_mapping_id) REFERENCES public.employee_shift_mappings(id);


--
-- TOC entry 3622 (class 2606 OID 42722)
-- Name: employee_roles employee_roles_assigned_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_roles
    ADD CONSTRAINT employee_roles_assigned_by_fkey FOREIGN KEY (assigned_by) REFERENCES public.employees(id);


--
-- TOC entry 3620 (class 2606 OID 42712)
-- Name: employee_roles employee_roles_employee_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_roles
    ADD CONSTRAINT employee_roles_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES public.employees(id) ON DELETE CASCADE;


--
-- TOC entry 3621 (class 2606 OID 42717)
-- Name: employee_roles employee_roles_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_roles
    ADD CONSTRAINT employee_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id) ON DELETE CASCADE;


--
-- TOC entry 3633 (class 2606 OID 50346)
-- Name: employee_shift_mappings employee_shift_mappings_assigned_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_shift_mappings
    ADD CONSTRAINT employee_shift_mappings_assigned_by_id_fkey FOREIGN KEY (assigned_by_id) REFERENCES public.employees(id);


--
-- TOC entry 3631 (class 2606 OID 50336)
-- Name: employee_shift_mappings employee_shift_mappings_employee_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_shift_mappings
    ADD CONSTRAINT employee_shift_mappings_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES public.employees(id);


--
-- TOC entry 3632 (class 2606 OID 50341)
-- Name: employee_shift_mappings employee_shift_mappings_shift_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employee_shift_mappings
    ADD CONSTRAINT employee_shift_mappings_shift_id_fkey FOREIGN KEY (shift_id) REFERENCES public.shifts(id);


--
-- TOC entry 3619 (class 2606 OID 42751)
-- Name: employees employees_work_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_work_location_id_fkey FOREIGN KEY (work_location_id) REFERENCES public.locations(id);


--
-- TOC entry 3611 (class 2606 OID 42158)
-- Name: departments fk_departments_parent_department_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT fk_departments_parent_department_id FOREIGN KEY (parent_department_id) REFERENCES public.departments(id);


--
-- TOC entry 3617 (class 2606 OID 42463)
-- Name: grades grades_parent_grade_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT grades_parent_grade_id_fkey FOREIGN KEY (parent_grade_id) REFERENCES public.grades(id);


--
-- TOC entry 3616 (class 2606 OID 42442)
-- Name: locations locations_country_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_country_id_fkey FOREIGN KEY (country_id) REFERENCES public.countries(id);


--
-- TOC entry 3618 (class 2606 OID 42486)
-- Name: projects projects_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id);


--
-- TOC entry 3644 (class 2606 OID 50557)
-- Name: punch_records punch_records_created_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.punch_records
    ADD CONSTRAINT punch_records_created_by_id_fkey FOREIGN KEY (created_by_id) REFERENCES public.employees(id);


--
-- TOC entry 3641 (class 2606 OID 50542)
-- Name: punch_records punch_records_employee_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.punch_records
    ADD CONSTRAINT punch_records_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES public.employees(id);


--
-- TOC entry 3642 (class 2606 OID 50547)
-- Name: punch_records punch_records_shift_mapping_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.punch_records
    ADD CONSTRAINT punch_records_shift_mapping_id_fkey FOREIGN KEY (shift_mapping_id) REFERENCES public.employee_shift_mappings(id);


--
-- TOC entry 3643 (class 2606 OID 50552)
-- Name: punch_records punch_records_work_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.punch_records
    ADD CONSTRAINT punch_records_work_location_id_fkey FOREIGN KEY (work_location_id) REFERENCES public.locations(id);


--
-- TOC entry 3615 (class 2606 OID 42297)
-- Name: resource_permissions resource_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT resource_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permissions(id);


--
-- TOC entry 3614 (class 2606 OID 42266)
-- Name: role_permissions role_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permissions(id);


--
-- TOC entry 3613 (class 2606 OID 42261)
-- Name: role_permissions role_permissions_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- TOC entry 3612 (class 2606 OID 42177)
-- Name: roles roles_parent_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_parent_role_id_fkey FOREIGN KEY (parent_role_id) REFERENCES public.roles(id);


--
-- TOC entry 3637 (class 2606 OID 50488)
-- Name: roster_entries roster_entries_employee_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_entries
    ADD CONSTRAINT roster_entries_employee_id_fkey FOREIGN KEY (employee_id) REFERENCES public.employees(id);


--
-- TOC entry 3639 (class 2606 OID 50498)
-- Name: roster_entries roster_entries_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_entries
    ADD CONSTRAINT roster_entries_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id);


--
-- TOC entry 3636 (class 2606 OID 50483)
-- Name: roster_entries roster_entries_roster_submission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_entries
    ADD CONSTRAINT roster_entries_roster_submission_id_fkey FOREIGN KEY (roster_submission_id) REFERENCES public.roster_submissions(id);


--
-- TOC entry 3638 (class 2606 OID 50493)
-- Name: roster_entries roster_entries_shift_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_entries
    ADD CONSTRAINT roster_entries_shift_id_fkey FOREIGN KEY (shift_id) REFERENCES public.shifts(id);


--
-- TOC entry 3640 (class 2606 OID 50525)
-- Name: roster_processing_logs roster_processing_logs_roster_submission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_processing_logs
    ADD CONSTRAINT roster_processing_logs_roster_submission_id_fkey FOREIGN KEY (roster_submission_id) REFERENCES public.roster_submissions(id);


--
-- TOC entry 3635 (class 2606 OID 50461)
-- Name: roster_submissions roster_submissions_processed_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_submissions
    ADD CONSTRAINT roster_submissions_processed_by_id_fkey FOREIGN KEY (processed_by_id) REFERENCES public.employees(id);


--
-- TOC entry 3634 (class 2606 OID 50456)
-- Name: roster_submissions roster_submissions_submitted_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roster_submissions
    ADD CONSTRAINT roster_submissions_submitted_by_id_fkey FOREIGN KEY (submitted_by_id) REFERENCES public.employees(id);


--
-- TOC entry 3626 (class 2606 OID 49359)
-- Name: shift_schedule_uploads shift_schedule_uploads_file_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shift_schedule_uploads
    ADD CONSTRAINT shift_schedule_uploads_file_id_fkey FOREIGN KEY (file_id) REFERENCES public.uploaded_files(id);


--
-- TOC entry 3628 (class 2606 OID 49369)
-- Name: shift_schedule_uploads shift_schedule_uploads_processed_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shift_schedule_uploads
    ADD CONSTRAINT shift_schedule_uploads_processed_by_fkey FOREIGN KEY (processed_by) REFERENCES public.employees(id);


--
-- TOC entry 3627 (class 2606 OID 49364)
-- Name: shift_schedule_uploads shift_schedule_uploads_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shift_schedule_uploads
    ADD CONSTRAINT shift_schedule_uploads_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.employees(id);


--
-- TOC entry 3629 (class 2606 OID 50117)
-- Name: shifts shifts_created_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_created_by_id_fkey FOREIGN KEY (created_by_id) REFERENCES public.employees(id);


--
-- TOC entry 3630 (class 2606 OID 50122)
-- Name: shifts shifts_updated_by_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shifts
    ADD CONSTRAINT shifts_updated_by_id_fkey FOREIGN KEY (updated_by_id) REFERENCES public.employees(id);


--
-- TOC entry 3625 (class 2606 OID 49337)
-- Name: uploaded_files uploaded_files_deleted_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.uploaded_files
    ADD CONSTRAINT uploaded_files_deleted_by_fkey FOREIGN KEY (deleted_by) REFERENCES public.employees(id);


--
-- TOC entry 3624 (class 2606 OID 49332)
-- Name: uploaded_files uploaded_files_processed_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.uploaded_files
    ADD CONSTRAINT uploaded_files_processed_by_fkey FOREIGN KEY (processed_by) REFERENCES public.employees(id);


--
-- TOC entry 3623 (class 2606 OID 49327)
-- Name: uploaded_files uploaded_files_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.uploaded_files
    ADD CONSTRAINT uploaded_files_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.employees(id);


-- Completed on 2025-07-25 16:14:57 IST

--
-- PostgreSQL database dump complete
--

