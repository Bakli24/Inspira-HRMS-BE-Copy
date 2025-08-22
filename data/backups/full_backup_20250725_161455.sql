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

DROP DATABASE IF EXISTS "InspiraHRDB";
--
-- TOC entry 3813 (class 1262 OID 41990)
-- Name: InspiraHRDB; Type: DATABASE; Schema: -; Owner: postgres
--

CREATE DATABASE "InspiraHRDB" WITH TEMPLATE = template0 ENCODING = 'UTF8' LOCALE = 'en_US.UTF-8';


ALTER DATABASE "InspiraHRDB" OWNER TO postgres;

\connect "InspiraHRDB"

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
-- TOC entry 3786 (class 0 OID 41991)
-- Dependencies: 209
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.alembic_version (version_num) FROM stdin;
fix_roster_timezone
\.


--
-- TOC entry 3807 (class 0 OID 50586)
-- Dependencies: 230
-- Data for Name: attendance_records; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.attendance_records (id, employee_id, attendance_date, shift_mapping_id, first_punch_in, last_punch_out, total_hours_worked, regular_hours, overtime_hours, break_time_taken, attendance_status, is_holiday, is_weekend, is_leave, created_at, updated_at) FROM stdin;
\.


--
-- TOC entry 3792 (class 0 OID 42309)
-- Dependencies: 215
-- Data for Name: audit_logs; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.audit_logs (id, user_id, action, resource_type, resource_id, module, permission_checked, result, details, ip_address, user_agent, "timestamp") FROM stdin;
\.


--
-- TOC entry 3793 (class 0 OID 42415)
-- Dependencies: 216
-- Data for Name: countries; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.countries (id, name, iso_code_2, iso_code_3, phone_code, currency_code, currency_symbol, is_active, created_at, updated_at, created_by) FROM stdin;
4096aa24-1fbc-4a3c-a927-0754fbebafcc	United States	US	USA	+1	USD	$	t	2025-07-22 20:29:31.114131	2025-07-22 20:29:31.114156	\N
20ed62ff-0a30-4488-81e1-1a9d3bc1c242	India	IN	IND	+91	INR	₹	t	2025-07-22 20:29:31.121434	2025-07-22 20:29:31.121437	\N
ec9cafc0-fdbd-4dd3-be81-db1da59f9539	United Kingdom	GB	GBR	+44	GBP	£	t	2025-07-22 20:29:31.125109	2025-07-22 20:29:31.125112	\N
baea0391-295f-46a8-a1b3-eb787448fce4	Canada	CA	CAN	+1	CAD	C$	t	2025-07-22 20:29:31.128582	2025-07-22 20:29:31.128587	\N
6f7db1f8-fef4-40df-8ac6-1212574d2df2	Australia	AU	AUS	+61	AUD	A$	t	2025-07-22 20:29:31.130712	2025-07-22 20:29:31.130714	\N
97bccd7c-9acb-460a-91d3-cd45b8cdec89	Germany	DE	DEU	+49	EUR	€	t	2025-07-22 20:29:31.132459	2025-07-22 20:29:31.132461	\N
b524a307-d8dd-4f6c-82f2-244480d095d7	France	FR	FRA	+33	EUR	€	t	2025-07-22 20:29:31.133765	2025-07-22 20:29:31.133767	\N
0dbd13d5-9893-4ab1-a7d2-f04e96e7467e	Japan	JP	JPN	+81	JPY	¥	t	2025-07-22 20:29:31.135081	2025-07-22 20:29:31.135082	\N
f519202f-9557-4554-89fa-35a671415071	China	CN	CHN	+86	CNY	¥	t	2025-07-22 20:29:31.136337	2025-07-22 20:29:31.136339	\N
1a0a7816-4b43-4361-9f14-09d65e31fbd8	Brazil	BR	BRA	+55	BRL	R$	t	2025-07-22 20:29:31.137919	2025-07-22 20:29:31.137921	\N
ca1a0ec1-6531-4b56-a28c-4e5bbb3127ea	Mexico	MX	MEX	+52	MXN	$	t	2025-07-22 20:29:31.139426	2025-07-22 20:29:31.139428	\N
543ab04f-02b3-4678-8d47-9eb25bd6ef29	South Korea	KR	KOR	+82	KRW	₩	t	2025-07-22 20:29:31.142615	2025-07-22 20:29:31.142619	\N
da63d6c0-b4cd-4eb9-a7e4-8f72f1e56038	Singapore	SG	SGP	+65	SGD	S$	t	2025-07-22 20:29:31.144418	2025-07-22 20:29:31.144421	\N
687836db-b9d5-42c3-8fad-1fff09154b3f	Netherlands	NL	NLD	+31	EUR	€	t	2025-07-22 20:29:31.145889	2025-07-22 20:29:31.145891	\N
bd1eb88a-d2fe-4471-82d8-4987241ac907	Switzerland	CH	CHE	+41	CHF	CHF	t	2025-07-22 20:29:31.147024	2025-07-22 20:29:31.147026	\N
fcb21195-f16d-4f97-93c4-f173e77e805d	Sweden	SE	SWE	+46	SEK	kr	t	2025-07-22 20:29:31.149006	2025-07-22 20:29:31.149008	\N
d9bcbb69-2a52-4d5c-866d-fa14279f611e	Norway	NO	NOR	+47	NOK	kr	t	2025-07-22 20:29:31.150407	2025-07-22 20:29:31.150409	\N
c108809a-34e3-4d0c-93e9-b6f6792b98eb	Denmark	DK	DNK	+45	DKK	kr	t	2025-07-22 20:29:31.151787	2025-07-22 20:29:31.151788	\N
25c04439-f72c-46ca-91dc-b864443c3458	Finland	FI	FIN	+358	EUR	€	t	2025-07-22 20:29:31.152976	2025-07-22 20:29:31.152978	\N
6349c12d-3adc-4f5e-9ed4-0cab62530832	Italy	IT	ITA	+39	EUR	€	t	2025-07-22 20:29:31.154209	2025-07-22 20:29:31.154211	\N
509d984f-702f-4e27-a91f-c6920417b6e9	Spain	ES	ESP	+34	EUR	€	t	2025-07-22 20:29:31.155386	2025-07-22 20:29:31.155388	\N
74f3d035-c989-4fe7-a4d8-73a3c79679a2	Portugal	PT	PRT	+351	EUR	€	t	2025-07-22 20:29:31.156521	2025-07-22 20:29:31.156523	\N
e616dde5-1a52-46dc-a502-e85c9a2f968a	Belgium	BE	BEL	+32	EUR	€	t	2025-07-22 20:29:31.157643	2025-07-22 20:29:31.157644	\N
c17925c4-faf2-47a3-aed1-27ba4748ef11	Austria	AT	AUT	+43	EUR	€	t	2025-07-22 20:29:31.158749	2025-07-22 20:29:31.158751	\N
91ab2164-cc5b-43cb-a6e4-5b088eaff882	Ireland	IE	IRL	+353	EUR	€	t	2025-07-22 20:29:31.159959	2025-07-22 20:29:31.159961	\N
9f5ec40e-a4a0-4c61-ac49-7623f22c8803	Poland	PL	POL	+48	PLN	zł	t	2025-07-22 20:29:31.161084	2025-07-22 20:29:31.161086	\N
2c405dd6-9af9-4e75-a515-9ca7e42c3590	Czech Republic	CZ	CZE	+420	CZK	Kč	t	2025-07-22 20:29:31.16236	2025-07-22 20:29:31.162362	\N
0321749a-9f17-4128-9377-edcde39d87d7	Hungary	HU	HUN	+36	HUF	Ft	t	2025-07-22 20:29:31.163612	2025-07-22 20:29:31.163613	\N
3482b8db-c090-49c2-8c85-da4469fcfd59	Greece	GR	GRC	+30	EUR	€	t	2025-07-22 20:29:31.164782	2025-07-22 20:29:31.164784	\N
0b51e5b3-9fbb-4bcc-8b49-2f02590f2780	Turkey	TR	TUR	+90	TRY	₺	t	2025-07-22 20:29:31.166116	2025-07-22 20:29:31.166118	\N
f461be54-071f-48dd-a9cf-ef9e29fa176d	Russia	RU	RUS	+7	RUB	₽	t	2025-07-22 20:29:31.16749	2025-07-22 20:29:31.167492	\N
a00e1418-6237-441e-aa35-c599745e311b	Ukraine	UA	UKR	+380	UAH	₴	t	2025-07-22 20:29:31.168794	2025-07-22 20:29:31.168796	\N
bb8a1e34-e3d4-4efb-a833-1a352e8dd712	Israel	IL	ISR	+972	ILS	₪	t	2025-07-22 20:29:31.169929	2025-07-22 20:29:31.169931	\N
a753b601-3a2a-417a-8a8d-f827f892675c	United Arab Emirates	AE	ARE	+971	AED	د.إ	t	2025-07-22 20:29:31.171089	2025-07-22 20:29:31.171091	\N
2c002db5-afbd-43c8-a51f-26754c8c70c1	Saudi Arabia	SA	SAU	+966	SAR	ر.س	t	2025-07-22 20:29:31.172564	2025-07-22 20:29:31.172566	\N
35d3c186-8af6-4e89-ae8d-3bda17041b6f	Egypt	EG	EGY	+20	EGP	£	t	2025-07-22 20:29:31.17387	2025-07-22 20:29:31.173872	\N
e6a0a2c0-52ef-4a3d-b7dc-dbbcdabd87bb	South Africa	ZA	ZAF	+27	ZAR	R	t	2025-07-22 20:29:31.175088	2025-07-22 20:29:31.17509	\N
1f317171-3726-4073-ab92-91c3b07b02f2	Nigeria	NG	NGA	+234	NGN	₦	t	2025-07-22 20:29:31.176259	2025-07-22 20:29:31.17626	\N
95af1486-cbce-47f7-90d6-db5d3d3cc4fa	Kenya	KE	KEN	+254	KES	KSh	t	2025-07-22 20:29:31.177335	2025-07-22 20:29:31.177337	\N
e29b1894-3298-4141-ba7f-3e3b77e2fe7c	Morocco	MA	MAR	+212	MAD	د.م.	t	2025-07-22 20:29:31.178367	2025-07-22 20:29:31.178369	\N
077106ff-8b6f-4cc8-9471-edcf77554f2d	Argentina	AR	ARG	+54	ARS	$	t	2025-07-22 20:29:31.18017	2025-07-22 20:29:31.180172	\N
1513b3f6-13c8-4f0d-8e05-5a6036a5a9e9	Chile	CL	CHL	+56	CLP	$	t	2025-07-22 20:29:31.181572	2025-07-22 20:29:31.181574	\N
b5a12d76-6e71-4fde-a07f-a326467deec7	Colombia	CO	COL	+57	COP	$	t	2025-07-22 20:29:31.182916	2025-07-22 20:29:31.182918	\N
288376fe-27fc-4c1e-88cf-264d3bf051a1	Peru	PE	PER	+51	PEN	S/	t	2025-07-22 20:29:31.18419	2025-07-22 20:29:31.184192	\N
a3c7724b-7668-4c3e-b287-6ab59201a242	Venezuela	VE	VEN	+58	VES	Bs.S	t	2025-07-22 20:29:31.185341	2025-07-22 20:29:31.185342	\N
f2b74eb5-374b-4cf6-8663-98d3b94bb98c	Thailand	TH	THA	+66	THB	฿	t	2025-07-22 20:29:31.186398	2025-07-22 20:29:31.1864	\N
a7e93b85-aa85-42d5-873f-19fe1b153ca2	Vietnam	VN	VNM	+84	VND	₫	t	2025-07-22 20:29:31.187633	2025-07-22 20:29:31.187635	\N
8abb5adb-9895-4db1-945b-288f5f700066	Malaysia	MY	MYS	+60	MYR	RM	t	2025-07-22 20:29:31.189072	2025-07-22 20:29:31.189073	\N
ba36f06e-6aea-4b0a-aa77-c7ef330e9e51	Indonesia	ID	IDN	+62	IDR	Rp	t	2025-07-22 20:29:31.190261	2025-07-22 20:29:31.190263	\N
63163950-c885-4995-b267-f0514dd2cb70	Philippines	PH	PHL	+63	PHP	₱	t	2025-07-22 20:29:31.191582	2025-07-22 20:29:31.191584	\N
c70aae81-ec72-4ecc-8301-a5a95a0dd955	Bangladesh	BD	BGD	+880	BDT	৳	t	2025-07-22 20:29:31.192724	2025-07-22 20:29:31.192725	\N
ed9c6728-f7b2-411c-900e-7d3e2c363e37	Pakistan	PK	PAK	+92	PKR	₨	t	2025-07-22 20:29:31.19387	2025-07-22 20:29:31.193872	\N
c9fd0db5-a4e1-420e-835b-0cb2ffbaa37f	Sri Lanka	LK	LKA	+94	LKR	Rs	t	2025-07-22 20:29:31.195047	2025-07-22 20:29:31.195049	\N
a373662c-8ba6-4487-97fd-cdc82be6cef3	Nepal	NP	NPL	+977	NPR	₨	t	2025-07-22 20:29:31.196219	2025-07-22 20:29:31.19622	\N
91320118-1511-4ded-a2bf-5ee1975664fe	New Zealand	NZ	NZL	+64	NZD	NZ$	t	2025-07-22 20:29:31.197329	2025-07-22 20:29:31.197331	\N
05c71caf-8563-4faf-9c84-4ffb2f353e24	Remote	RM	RMT	+0	USD	$	t	2025-07-23 13:22:29.180254	2025-07-23 13:22:29.18251	\N
\.


--
-- TOC entry 3787 (class 0 OID 42099)
-- Dependencies: 210
-- Data for Name: departments; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.departments (id, name, code, description, parent_department_id, department_head_id, is_active, created_at, updated_at, created_by) FROM stdin;
b72a859d-c9d4-4abd-9840-fcff7e3f1add	Executive Leadership	EXEC	C-Level executives and senior leadership team	\N	\N	t	2025-07-23 13:21:39.223106	2025-07-23 13:21:39.224572	\N
44b40966-76f8-423c-b6ed-eaf7c8479b08	Human Resources	HR	Employee relations, talent acquisition, and HR operations	\N	\N	t	2025-07-23 13:21:39.229962	2025-07-23 13:21:39.231227	\N
c9cd3c25-8ff4-4d15-8bbf-c3f705d3176b	Technology & Engineering	TECH	Software development, infrastructure, and technical operations	\N	\N	t	2025-07-23 13:21:39.234483	2025-07-23 13:21:39.238999	\N
432041d4-9d38-4976-8b51-9631c122ece4	Product Management	PROD	Product strategy, roadmap, and user experience	\N	\N	t	2025-07-23 13:21:39.246079	2025-07-23 13:21:39.246602	\N
1baea8f9-e005-4775-a344-9b05d80f2055	Operations	OPS	Business operations, process improvement, and quality assurance	\N	\N	t	2025-07-23 13:21:39.2517	2025-07-23 13:21:39.255394	\N
c932cdd0-effd-46dd-83d1-ba926e00c627	Sales & Business Development	SALES	Revenue generation, client acquisition, and business partnerships	\N	\N	t	2025-07-23 13:21:39.257204	2025-07-23 13:21:39.257593	\N
6db68826-7142-477c-ad4c-1f443be91471	Marketing	MKT	Brand management, digital marketing, and growth strategies	\N	\N	t	2025-07-23 13:21:39.268357	2025-07-23 13:21:39.26876	\N
642280c0-07cc-4cfd-97d9-a3f8a6d35a56	Finance & Accounting	FIN	Financial planning, accounting, and treasury operations	\N	\N	t	2025-07-23 13:21:39.272695	2025-07-23 13:21:39.2733	\N
b0c70bc4-bddc-4bec-9d89-de04f769fb05	Customer Success	CS	Client relationship management and customer support	\N	\N	t	2025-07-23 13:21:39.275306	2025-07-23 13:21:39.276128	\N
bec7576b-17b6-4892-84fe-31964d35d79c	Legal & Compliance	LEGAL	Legal affairs, contracts, and regulatory compliance	\N	\N	t	2025-07-23 13:21:39.27799	2025-07-23 13:21:39.278624	\N
6cc32c60-ac91-4359-8c3f-1e24964a0e70	Research & Development	RND	Innovation, research initiatives, and emerging technologies	\N	\N	t	2025-07-23 13:21:39.282878	2025-07-23 13:21:39.283359	\N
b9e9a15f-6619-4ac1-9003-cba43029f728	Quality Assurance	QA	Software testing, quality control, and process validation	\N	\N	t	2025-07-23 13:21:39.28639	2025-07-23 13:21:39.286934	\N
65c111c2-8e0d-465a-8594-144ed15721ef	Design & User Experience	UX	UI/UX design, graphic design, and user research	\N	\N	t	2025-07-23 13:21:39.287643	2025-07-23 13:21:39.287924	\N
b6d32280-be5c-4b41-b552-3a469be784d8	Content & Communications	CONT	Content creation, technical writing, and internal communications	\N	\N	t	2025-07-23 13:21:39.288425	2025-07-23 13:21:39.2887	\N
fbb2a754-bf4d-4a79-b740-63b701ecc842	Facilities & Administration	FAC	Office management, facilities, and administrative support	\N	\N	t	2025-07-23 13:21:39.2894	2025-07-23 13:21:39.289589	\N
dfc64818-5ed9-4573-b100-9edfdfaf3ed7	Endpoint Security	ENDPOINT_SECURITY	Endpoint Security Department	\N	\N	t	2025-07-23 20:02:40.766161	2025-07-23 20:02:40.766164	\N
9bbbe907-5d05-442c-ab18-4a989320543b	IDM Security	IDM_SECURITY	IDM Security Department	\N	\N	t	2025-07-23 20:02:40.768031	2025-07-23 20:02:40.768033	\N
a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	Network Security	NETWORK_SECURITY	Network Security Department	\N	\N	t	2025-07-23 20:02:40.770632	2025-07-23 20:02:40.770634	\N
\.


--
-- TOC entry 3798 (class 0 OID 42699)
-- Dependencies: 221
-- Data for Name: employee_roles; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.employee_roles (id, employee_id, role_id, assigned_by, assigned_at, is_active, context_type, context_id, effective_from, effective_until, created_at, updated_at) FROM stdin;
8030ed26-53e1-43df-9b81-6688cee21dc9	be9d793d-daa7-4b37-8b3e-4e1085ff5e28	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	\N	2025-07-23 10:09:16.446793	t	\N	\N	2025-07-23 10:09:16.446763	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
9650d0fe-7a8a-47bc-9aa2-208353673442	edd69645-955a-4ec8-91d9-66bb237ecb9e	b5442ce4-f3a1-43ca-945a-5ce9012659ef	\N	2025-07-23 10:09:16.451841	t	\N	\N	2025-07-23 10:09:16.451835	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
7983dd8b-ece6-449d-9eef-4157379c6737	3b59168d-00fe-49bb-87a6-457968f17083	f970b583-f0b1-4945-a120-378a510b22b7	\N	2025-07-23 10:09:16.461502	t	\N	\N	2025-07-23 10:09:16.461492	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
fea76c40-2b94-4442-abc1-6dddbead0380	3f74dade-4639-4ef7-a852-e2219c56e9fb	f970b583-f0b1-4945-a120-378a510b22b7	\N	2025-07-23 10:09:16.466915	t	\N	\N	2025-07-23 10:09:16.466905	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
252b5753-8b0f-471d-9c51-84c1b0f1b64d	422d9c6f-5880-49ee-b59e-dbfce85d279b	5b95a047-66bb-499e-8b71-e51633bbcf8f	\N	2025-07-23 10:09:16.47359	t	\N	\N	2025-07-23 10:09:16.473584	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
b7581916-4db1-41eb-8b2d-4b5baef08129	ef60b064-5baf-43f8-9bd5-5e9548711512	5b95a047-66bb-499e-8b71-e51633bbcf8f	\N	2025-07-23 10:09:16.482853	t	\N	\N	2025-07-23 10:09:16.482848	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
aa77a23d-48a5-4889-a3c4-dde98f3c07b7	4b990fc9-0079-4a1e-b32e-028a44cc9957	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.487712	t	\N	\N	2025-07-23 10:09:16.487704	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
61051f88-9bf0-4188-8cef-a7785f9a0632	5bef6a81-0f1c-4eac-b619-67b720269da0	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.490154	t	\N	\N	2025-07-23 10:09:16.490149	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
3a274e0e-eefa-4d38-9827-e53e2ff55736	3a306e39-cb39-412c-b70b-3d13a5e20420	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.492115	t	\N	\N	2025-07-23 10:09:16.49211	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
c25e2aa5-246d-4fe4-b3d6-928ea71d32b1	885ef412-c041-4b27-9b27-48343e8eb2cc	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.494183	t	\N	\N	2025-07-23 10:09:16.494178	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
4d914eae-ae71-4c86-8b2f-f04c8bd1acaf	4b46f858-1377-49d0-8587-67d75418160c	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.496213	t	\N	\N	2025-07-23 10:09:16.496207	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
bd844c6d-9e5c-44c0-bb72-398e3851c78a	402c31bc-75d0-4180-8fcf-68bfacb6fee8	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.499157	t	\N	\N	2025-07-23 10:09:16.499152	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
e386628b-00fb-4a95-8f7a-756cf37b40e1	d6cb6496-2fb9-4aa1-b1eb-45da7c4fd755	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.501055	t	\N	\N	2025-07-23 10:09:16.50105	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
7fe02001-8a03-4926-94c6-a47f436cb101	dfbff099-edd4-418e-bfa6-d3c1041359e8	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.503927	t	\N	\N	2025-07-23 10:09:16.503921	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
0ceedc6d-95b2-455b-8ec7-52473dbea3b0	567f82f3-bee9-45cc-b724-503140fd2b00	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-23 10:09:16.506517	t	\N	\N	2025-07-23 10:09:16.506512	\N	2025-07-23 06:09:16.414981	2025-07-23 06:09:16.414981
8d50da8c-883c-4414-9658-1b54a03a7c6b	652c057d-40f0-4aeb-ba8d-cd26b209bdc4	c521b751-a0e8-495b-b89a-77fec6c9281e	\N	2025-07-25 09:42:36.006891	t	\N	\N	2025-07-25 09:42:36.006873	\N	2025-07-25 05:42:35.990579	2025-07-25 05:42:35.990579
\.


--
-- TOC entry 3802 (class 0 OID 50329)
-- Dependencies: 225
-- Data for Name: employee_shift_mappings; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.employee_shift_mappings (id, employee_id, shift_id, effective_from, effective_to, is_active, is_permanent, timezone, assigned_by_id, notes, created_at, updated_at) FROM stdin;
\.


--
-- TOC entry 3797 (class 0 OID 42634)
-- Dependencies: 220
-- Data for Name: employees; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.employees (id, employee_id, employee_number, username, email, password_hash, is_password_set, password_reset_token, password_reset_expires, last_login, login_attempts, is_locked, title, first_name, middle_name, last_name, suffix, preferred_name, personal_email, phone, mobile, emergency_contact_name, emergency_contact_phone, emergency_contact_relation, date_of_birth, gender, marital_status, nationality, date_joined, date_of_confirmation, employment_type, status, termination_date, termination_reason, notice_period_days, department_id, grade_id, base_location_id, current_project_id, manager_l1_id, manager_l2_id, hr_partner_id, job_title, job_description, skills, certifications, is_remote_eligible, work_from_home_days, is_active, is_admin, is_hr, is_manager, is_finance, is_system_user, bio, profile_picture_url, linkedin_url, created_at, updated_at, created_by, work_location_id) FROM stdin;
27235e30-8bfc-4318-80fb-8b83a3085307	IEIPL2708	\N	sudsam	sudipta.samal@inspiraenterprise.com	$2b$12$Zhud6lBz1mp9kfX9c/eZWu367xwAY4IUGzLF5gvL93bHPfmZEjbWK	t	\N	\N	\N	0	f	\N	Sudipta	\N	Samal	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 05:29:43.583897	2025-07-23 05:29:43.5839	64cea40a-2216-4764-b99b-ede3f66291a0	\N
be9d793d-daa7-4b37-8b3e-4e1085ff5e28	HR001	\N	sarah.johnson	sarah.johnson@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Sarah	\N	Johnson	\N	\N	\N	+1-555-0101	+1-555-0102	Sarah Emergency Contact	+1-555-0101	Family	1985-03-15	FEMALE	MARRIED	American	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	44b40966-76f8-423c-b6ed-eaf7c8479b08	\N	df730fb4-661e-4125-b440-bca542efe6b1	1513c3ed-843b-4c39-b88b-e430cc1cb260	\N	\N	\N	HR Manager	\N	\N	\N	f	0	t	f	t	t	f	t	\N	\N	\N	2025-07-23 10:09:16.434532	2025-07-24 08:02:36.694048	\N	df730fb4-661e-4125-b440-bca542efe6b1
edd69645-955a-4ec8-91d9-66bb237ecb9e	HR002	\N	raj.patel	raj.patel@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Raj	\N	Patel	\N	\N	\N	+91-98765-43210	+91-98765-43211	Raj Emergency Contact	+91-98765-43210	Family	1988-07-22	MALE	SINGLE	Indian	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	44b40966-76f8-423c-b6ed-eaf7c8479b08	\N	8d3a55a6-a21f-4aef-b4af-173f00640ed7	55a9a7dc-71cc-4a5f-b05b-30d509c7bf60	be9d793d-daa7-4b37-8b3e-4e1085ff5e28	\N	\N	HR Coordinator	\N	\N	\N	f	0	t	f	t	f	f	t	\N	\N	\N	2025-07-23 10:09:16.450886	2025-07-24 08:02:36.699699	\N	8d3a55a6-a21f-4aef-b4af-173f00640ed7
64cea40a-2216-4764-b99b-ede3f66291a0	ADMIN001	\N	admin	admin@inspira.com	$2b$12$BzR1D4pr4AufuRQlRapdk.zndillKSoIT9x.NE4nQxDKz7rjI/OtK	t	\N	\N	2025-07-25 10:37:22.596729	0	f	\N	Super	\N	Administrator	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	\N	\N	\N	\N	\N	\N	\N	System Administrator	\N	\N	\N	f	0	t	t	f	f	f	t	\N	\N	\N	2025-07-23 04:31:28.57319	2025-07-25 10:37:22.598372	\N	\N
3b59168d-00fe-49bb-87a6-457968f17083	MGR001	\N	maria.garcia	maria.garcia@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Maria	\N	Garcia	\N	\N	\N	+34-91-123-4567	+34-91-123-4568	Maria Emergency Contact	+34-91-123-4567	Family	1982-11-08	FEMALE	MARRIED	Spanish	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	1baea8f9-e005-4775-a344-9b05d80f2055	\N	43d471d8-537c-4f81-850c-5f6a9fb604b3	8811bb98-3329-400f-a6a2-b11b0d13a0f6	be9d793d-daa7-4b37-8b3e-4e1085ff5e28	\N	\N	Operations Manager	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.459815	2025-07-23 13:32:15.655061	\N	43d471d8-537c-4f81-850c-5f6a9fb604b3
3f74dade-4639-4ef7-a852-e2219c56e9fb	MGR002	\N	james.smith	james.smith@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	James	\N	Smith	\N	\N	\N	+44-20-7946-0958	+44-79-4612-3456	James Emergency Contact	+44-20-7946-0958	Family	1980-05-12	MALE	MARRIED	British	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	c9cd3c25-8ff4-4d15-8bbf-c3f705d3176b	\N	9a4c4105-0f46-4108-b840-de3bb23e34e2	1513c3ed-843b-4c39-b88b-e430cc1cb260	\N	\N	\N	Technology Director	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.465576	2025-07-23 13:32:15.657434	\N	9a4c4105-0f46-4108-b840-de3bb23e34e2
422d9c6f-5880-49ee-b59e-dbfce85d279b	TL001	\N	yuki.tanaka	yuki.tanaka@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Yuki	\N	Tanaka	\N	\N	\N	+81-3-1234-5678	+81-90-1234-5678	Yuki Emergency Contact	+81-3-1234-5678	Family	1990-02-28	FEMALE	SINGLE	Japanese	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	c9cd3c25-8ff4-4d15-8bbf-c3f705d3176b	\N	2774ce59-b7c9-4298-83b9-8a818f3abee6	55a9a7dc-71cc-4a5f-b05b-30d509c7bf60	3f74dade-4639-4ef7-a852-e2219c56e9fb	\N	\N	Senior Developer	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.470189	2025-07-23 13:32:15.660336	\N	c014a035-23e2-43ca-b0b0-ae4efce18515
ef60b064-5baf-43f8-9bd5-5e9548711512	TL002	\N	hans.mueller	hans.mueller@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Hans	\N	Mueller	\N	\N	\N	+49-30-12345678	+49-176-12345678	Hans Emergency Contact	+49-30-12345678	Family	1987-09-15	MALE	MARRIED	German	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	c9cd3c25-8ff4-4d15-8bbf-c3f705d3176b	\N	dc791dad-83aa-48cc-bcad-bb0d06aa4b68	fb7c5b99-0e88-430e-85ab-a0e008e52547	3f74dade-4639-4ef7-a852-e2219c56e9fb	\N	\N	Team Lead	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.480128	2025-07-23 13:32:15.661176	\N	dc791dad-83aa-48cc-bcad-bb0d06aa4b68
4b990fc9-0079-4a1e-b32e-028a44cc9957	EMP001	\N	fatima.al.zahra	fatima.alzahra@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Fatima	\N	Al-Zahra	\N	\N	\N	+971-4-123-4567	+971-50-123-4567	Fatima Emergency Contact	+971-4-123-4567	Family	1992-06-10	FEMALE	SINGLE	Emirati	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	6db68826-7142-477c-ad4c-1f443be91471	\N	ce31d5e9-3acc-4117-a2fe-c94ab0b89733	fb7c5b99-0e88-430e-85ab-a0e008e52547	3b59168d-00fe-49bb-87a6-457968f17083	\N	\N	Marketing Specialist	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.486203	2025-07-23 13:32:15.661955	\N	ce31d5e9-3acc-4117-a2fe-c94ab0b89733
5bef6a81-0f1c-4eac-b619-67b720269da0	EMP002	\N	liam.oconnor	liam.oconnor@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Liam	\N	O'Connor	\N	\N	\N	+61-2-9876-5432	+61-4-1234-5678	Liam Emergency Contact	+61-2-9876-5432	Family	1991-12-03	MALE	SINGLE	Australian	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	c932cdd0-effd-46dd-83d1-ba926e00c627	\N	b28f9290-5c2a-4b21-b102-d9123af6eef4	fb7c5b99-0e88-430e-85ab-a0e008e52547	3b59168d-00fe-49bb-87a6-457968f17083	\N	\N	Sales Representative	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.4896	2025-07-23 13:32:15.662633	\N	b28f9290-5c2a-4b21-b102-d9123af6eef4
3a306e39-cb39-412c-b70b-3d13a5e20420	EMP003	\N	priya.sharma	priya.sharma@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Priya	\N	Sharma	\N	\N	\N	+91-11-2345-6789	+91-98765-43219	Priya Emergency Contact	+91-11-2345-6789	Family	1993-04-18	FEMALE	MARRIED	Indian	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	642280c0-07cc-4cfd-97d9-a3f8a6d35a56	\N	8d3a55a6-a21f-4aef-b4af-173f00640ed7	8811bb98-3329-400f-a6a2-b11b0d13a0f6	be9d793d-daa7-4b37-8b3e-4e1085ff5e28	\N	\N	Financial Analyst	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.491567	2025-07-23 13:32:15.663394	\N	c014a035-23e2-43ca-b0b0-ae4efce18515
885ef412-c041-4b27-9b27-48343e8eb2cc	EMP004	\N	jean.dupont	jean.dupont@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Jean	\N	Dupont	\N	\N	\N	+33-1-42-12-34-56	+33-6-12-34-56-78	Jean Emergency Contact	+33-1-42-12-34-56	Family	1989-08-25	MALE	SINGLE	French	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	65c111c2-8e0d-465a-8594-144ed15721ef	\N	c014a035-23e2-43ca-b0b0-ae4efce18515	55a9a7dc-71cc-4a5f-b05b-30d509c7bf60	3f74dade-4639-4ef7-a852-e2219c56e9fb	\N	\N	UX Designer	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.493517	2025-07-23 13:32:15.664041	\N	c014a035-23e2-43ca-b0b0-ae4efce18515
4b46f858-1377-49d0-8587-67d75418160c	EMP005	\N	chen.wei	chen.wei@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Chen	\N	Wei	\N	\N	\N	+86-10-1234-5678	+86-138-0013-8000	Chen Emergency Contact	+86-10-1234-5678	Family	1994-01-30	MALE	SINGLE	Chinese	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	6cc32c60-ac91-4359-8c3f-1e24964a0e70	\N	7f8650f4-d0a4-4d00-90f2-9bd533783dda	fb7c5b99-0e88-430e-85ab-a0e008e52547	3f74dade-4639-4ef7-a852-e2219c56e9fb	\N	\N	Research Engineer	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.495645	2025-07-23 13:32:15.664775	\N	7f8650f4-d0a4-4d00-90f2-9bd533783dda
402c31bc-75d0-4180-8fcf-68bfacb6fee8	EMP006	\N	sofia.rossi	sofia.rossi@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Sofia	\N	Rossi	\N	\N	\N	+39-06-1234-5678	+39-345-123-4567	Sofia Emergency Contact	+39-06-1234-5678	Family	1990-10-12	FEMALE	MARRIED	Italian	2025-07-23	\N	PART_TIME	ACTIVE	\N	\N	30	b6d32280-be5c-4b41-b552-3a469be784d8	\N	c014a035-23e2-43ca-b0b0-ae4efce18515	fb7c5b99-0e88-430e-85ab-a0e008e52547	3b59168d-00fe-49bb-87a6-457968f17083	\N	\N	Content Specialist	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.498595	2025-07-23 13:32:15.665454	\N	c014a035-23e2-43ca-b0b0-ae4efce18515
d6cb6496-2fb9-4aa1-b1eb-45da7c4fd755	EMP007	\N	ahmed.hassan	ahmed.hassan@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Ahmed	\N	Hassan	\N	\N	\N	+20-2-1234-5678	+20-10-1234-5678	Ahmed Emergency Contact	+20-2-1234-5678	Family	1986-03-20	MALE	MARRIED	Egyptian	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	b0c70bc4-bddc-4bec-9d89-de04f769fb05	\N	ce31d5e9-3acc-4117-a2fe-c94ab0b89733	fb7c5b99-0e88-430e-85ab-a0e008e52547	3b59168d-00fe-49bb-87a6-457968f17083	\N	\N	Customer Success Manager	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.500487	2025-07-23 13:32:15.666288	\N	ce31d5e9-3acc-4117-a2fe-c94ab0b89733
dfbff099-edd4-418e-bfa6-d3c1041359e8	EMP008	\N	anna.kowalski	anna.kowalski@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Ms.	Anna	\N	Kowalski	\N	\N	\N	+48-22-123-45-67	+48-601-234-567	Anna Emergency Contact	+48-22-123-45-67	Family	1995-07-08	FEMALE	SINGLE	Polish	2025-07-23	\N	CONTRACT	ACTIVE	\N	\N	30	b9e9a15f-6619-4ac1-9003-cba43029f728	\N	dc791dad-83aa-48cc-bcad-bb0d06aa4b68	1513c3ed-843b-4c39-b88b-e430cc1cb260	3f74dade-4639-4ef7-a852-e2219c56e9fb	\N	\N	QA Engineer	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.503051	2025-07-23 13:32:15.667198	\N	dc791dad-83aa-48cc-bcad-bb0d06aa4b68
567f82f3-bee9-45cc-b724-503140fd2b00	EMP009	\N	carlos.rodriguez	carlos.rodriguez@inspira.com	$2b$12$PCMuWFewIm2ZInNGRnL3nubUAlr/I5sYwW7SkHdF16zr9zxjWaLdC	t	\N	\N	\N	0	f	Mr.	Carlos	\N	Rodriguez	\N	\N	\N	+52-55-1234-5678	+52-55-9876-5432	Carlos Emergency Contact	+52-55-1234-5678	Family	1988-11-15	MALE	DIVORCED	Mexican	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	1baea8f9-e005-4775-a344-9b05d80f2055	\N	03cd6f48-fbcd-4ace-bc69-eba445a695d9	55a9a7dc-71cc-4a5f-b05b-30d509c7bf60	3b59168d-00fe-49bb-87a6-457968f17083	\N	\N	Operations Coordinator	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 10:09:16.505854	2025-07-23 13:32:15.668693	\N	03cd6f48-fbcd-4ace-bc69-eba445a695d9
ae4f35bd-6dc1-436e-a6a5-fd7694615ea1	EMPID4563	\N	empid4563	aarav.sharma@testcompany.com	$2b$12$ZKLsdyOJTJUa.H/s0NEBVuaBklBIAOsE2SquQ0sBxatBtpjPbz73i	t	\N	\N	\N	0	f	Ms.	Aarav	\N	Sharma	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	dfc64818-5ed9-4573-b100-9edfdfaf3ed7	\N	071bcdbe-3bac-44ae-8ea4-63150a3d6051	\N	\N	\N	\N	L1 - Endpoint Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:41.113311	2025-07-23 20:02:41.113314	\N	\N
3b98f9ab-c082-4a69-9dc3-561cbae3d100	EMPID4564	\N	empid4564	priya.iyer@testcompany.com	$2b$12$sRkDh/9oB8pSbFjMrtJAc.r7uQ4Pgc4RlrAZhuG8ii7bnoGe07QL.	t	\N	\N	\N	0	f	Ms.	Priya	\N	Iyer	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	dfc64818-5ed9-4573-b100-9edfdfaf3ed7	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L2 - Endpoint Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:41.390025	2025-07-23 20:02:41.390029	\N	\N
823b4a6e-85c9-44ac-9970-2c07b12a53d0	EMPID4565	\N	empid4565	rohan.mehta@testcompany.com	$2b$12$Q8PvdFdq0I0jmRbxEkrQQOtRvLnVqiGgrRUrfDl8I65d7OmYJbv7K	t	\N	\N	\N	0	f	Mr.	Rohan	\N	Mehta	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	dfc64818-5ed9-4573-b100-9edfdfaf3ed7	\N	f9adeaa4-9714-48c1-8aa2-8be6fd157023	\N	\N	\N	\N	L2 - Endpoint Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:41.600605	2025-07-23 20:02:41.600609	\N	\N
034ffba5-3ff3-4612-87e1-c50a479ffd08	EMPID4566	\N	empid4566	kavya.nair@testcompany.com	$2b$12$qoJVggmmtd3jOYDnqE7OfuCF/7sxIhnZ9KNdyNy1fwxgmZpg4PXo6	t	\N	\N	\N	0	f	Ms.	Kavya	\N	Nair	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	dfc64818-5ed9-4573-b100-9edfdfaf3ed7	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L2 - Endpoint Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:41.856863	2025-07-23 20:02:41.856866	\N	\N
8141e6f4-f37e-43b6-84d7-8bfc5b25a88a	EMPID4567	\N	empid4567	arjun.verma@testcompany.com	$2b$12$KPkwjBEEwQ2ZBlUR9IdIoeotj/xeDgtKnEobkZD6RfGJy1EwNjxsC	t	\N	\N	\N	0	f	Mr.	Arjun	\N	Verma	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	dfc64818-5ed9-4573-b100-9edfdfaf3ed7	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L1 - Endpoint Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:42.104869	2025-07-23 20:02:42.104875	\N	\N
973b6bbf-325b-4df0-bfbb-df60f8b955fc	EMPID4568	\N	empid4568	sneha.reddy@testcompany.com	$2b$12$6MRUCHZcn1J8pygo4jAe6.W5aWcMEvoNqQm4FBCwY8kpEhqJWsFEO	t	\N	\N	\N	0	f	Ms.	Sneha	\N	Reddy	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L2 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:42.324187	2025-07-23 20:02:42.32419	\N	\N
acecfee1-b7d6-4f7c-9bdc-a2c54a973d93	EMPID4569	\N	empid4569	vivaan.kapoor@testcompany.com	$2b$12$OH7eX6n5ZaoR6HJXaaJ0D.r8r3/f5sA3caP9Pb9BF9slEub5CLF0a	t	\N	\N	\N	0	f	Ms.	Vivaan	\N	Kapoor	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L1 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:42.580953	2025-07-23 20:02:42.580957	\N	\N
001a3095-cfbe-49df-a2c1-257a26daf05f	EMPID4570	\N	empid4570	ananya.joshi@testcompany.com	$2b$12$ufYF/aa8lm/Yte1px3WNl.yRJefoHIBunLeu.qx5Y9.vgk6h.ci5a	t	\N	\N	\N	0	f	Ms.	Ananya	\N	Joshi	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L1 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:42.821793	2025-07-23 20:02:42.821796	\N	\N
32964a3c-4933-449e-8004-44b6732be2ab	EMPID4571	\N	empid4571	krish.patel@testcompany.com	$2b$12$0jumB9TwpW7FYW4IUAuTyeGiL04Wi1jtMbM1T3YR.j6pnUIqCp8.u	t	\N	\N	\N	0	f	Ms.	Krish	\N	Patel	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L1 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:43.029485	2025-07-23 20:02:43.029488	\N	\N
0c502c0a-a350-49a1-a6ed-599a53a9eb68	EMPID4572	\N	empid4572	meera.das@testcompany.com	$2b$12$wTcx7SQqcWL8MyAJtneXzO72KzqkJjjBZDfLIOPdMKmgRE9ftxfbK	t	\N	\N	\N	0	f	Ms.	Meera	\N	Das	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L1 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:43.24584	2025-07-23 20:02:43.245843	\N	\N
6bd6da3c-f865-44a5-a97e-46d8493671a5	EMPID4573	\N	empid4573	aditya.rao@testcompany.com	$2b$12$iwbYneYIeS7Uo0jvWyMTM.cz/A61QoRku2UNAsp9wWmWPcYA46yKi	t	\N	\N	\N	0	f	Ms.	Aditya	\N	Rao	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	3249eb3b-b26c-4f1f-87b8-93439b503170	\N	\N	\N	\N	L2 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:43.466388	2025-07-23 20:02:43.466391	\N	\N
3ce398fb-99f4-47ef-ae83-4efbbb335d5d	EMPID4574	\N	empid4574	nisha.malhotra@testcompany.com	$2b$12$txUsTCtfGOC6Cycw/QZuO.gXnVPzDAAwDt4s8DesSTiWZRLBW4WPa	t	\N	\N	\N	0	f	Ms.	Nisha	\N	Malhotra	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	9bbbe907-5d05-442c-ab18-4a989320543b	\N	f9adeaa4-9714-48c1-8aa2-8be6fd157023	\N	\N	\N	\N	L1 - IDM Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:43.68695	2025-07-23 20:02:43.686954	\N	\N
844a3f56-5ebd-422f-9e8f-399dad3229fa	EMPID4575	\N	empid4575	dev.sen@testcompany.com	$2b$12$DbwsdfQcwB2KtszlfaRIpuSowYOLN4zfsMSL73CTth4jLC5owTBaW	t	\N	\N	\N	0	f	Ms.	Dev	\N	Sen	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	\N	071bcdbe-3bac-44ae-8ea4-63150a3d6051	\N	\N	\N	\N	L2 - Network Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:43.916142	2025-07-23 20:02:43.916145	\N	\N
97763fbb-2b68-49c0-b668-231354294a0c	EMPID4576	\N	empid4576	ishita.jain@testcompany.com	$2b$12$cIr5s4gvmP4O7YeEr2yWZuqrPcgXmcOkEqKWB6c4Q.eiGPeQ9u1AO	t	\N	\N	\N	0	f	Ms.	Ishita	\N	Jain	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	\N	f9adeaa4-9714-48c1-8aa2-8be6fd157023	\N	\N	\N	\N	L2 - Network Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:44.146692	2025-07-23 20:02:44.146695	\N	\N
9e1635e5-4c79-4fb8-82d5-47ad242a3306	EMPID4577	\N	empid4577	kunal.bhatia@testcompany.com	$2b$12$E8uHL2XgpppUoFTU4HNOROZLxzqGJxcb2tVALGDBdVVfaaMnuz5Be	t	\N	\N	\N	0	f	Ms.	Kunal	\N	Bhatia	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	\N	f9adeaa4-9714-48c1-8aa2-8be6fd157023	\N	\N	\N	\N	L1 - Network Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:44.349945	2025-07-23 20:02:44.349949	\N	\N
21afedb9-4913-4981-a666-ffd87a1cc34f	EMPID4578	\N	empid4578	tanya.menon@testcompany.com	$2b$12$IIijeokCGUbgwODetuEl9.Z.890dr7wHrJ5A7X6AmUuvP18AUVhBy	t	\N	\N	\N	0	f	Ms.	Tanya	\N	Menon	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	\N	f9adeaa4-9714-48c1-8aa2-8be6fd157023	\N	\N	\N	\N	L3 - Network Security	\N	\N	\N	f	0	t	f	f	t	f	t	\N	\N	\N	2025-07-23 20:02:44.560259	2025-07-23 20:02:44.560262	\N	\N
2fbe5687-2a07-4f59-9aa4-f5cc448ea290	EMPID4579	\N	empid4579	rahul.chatterjee@testcompany.com	$2b$12$w5IYoeadlIyUaiB/rBd1Ke1MOmjoQtgGYiAZiyxTNKz1TdoIQiYzi	t	\N	\N	\N	0	f	Ms.	Rahul	\N	Chatterjee	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	\N	0bca2d75-b17f-46c3-ae79-48673d5d6431	\N	\N	\N	\N	L1 - Network Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:44.779186	2025-07-23 20:02:44.779189	\N	\N
652c057d-40f0-4aeb-ba8d-cd26b209bdc4	EMPID4580	\N	empid4580	pooja.agarwal@testcompany.com	$2b$12$CJOShM1HYb8Jqu7SgQbPHO6YPje.AUgtyggKJsfdUzntO0rzSByC.	t	\N	\N	\N	0	f	Ms.	Pooja	\N	Agarwal	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	\N	2024-01-01	\N	FULL_TIME	ACTIVE	\N	\N	30	a8b0fefa-ab5f-4d4b-bbec-763e382c19e5	\N	3249eb3b-b26c-4f1f-87b8-93439b503170	\N	\N	\N	\N	L2 - Network Security	\N	\N	\N	f	0	t	f	f	f	f	t	\N	\N	\N	2025-07-23 20:02:44.986888	2025-07-25 09:41:10.118976	\N	\N
\.


--
-- TOC entry 3795 (class 0 OID 42448)
-- Dependencies: 218
-- Data for Name: grades; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.grades (id, name, code, level, description, min_salary, max_salary, currency, parent_grade_id, sort_order, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- TOC entry 3794 (class 0 OID 42429)
-- Dependencies: 217
-- Data for Name: locations; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.locations (id, name, location_code, location_type, address_line1, address_line2, city, state, postal_code, country_id, latitude, longitude, phone, email, timezone, is_active, capacity, created_at, updated_at, created_by) FROM stdin;
df730fb4-661e-4125-b440-bca542efe6b1	San Francisco HQ	SAN_FRANCISCO_HQ	HEADQUARTERS	123 Market Street	Floor 25	San Francisco	California	94105	4096aa24-1fbc-4a3c-a927-0754fbebafcc	\N	\N	\N	\N	America/Los_Angeles	t	500	2025-07-23 13:23:43.510367	2025-07-23 13:23:43.511774	\N
43d471d8-537c-4f81-850c-5f6a9fb604b3	New York Office	NEW_YORK_OFFICE	BRANCH_OFFICE	456 Fifth Avenue	Suite 2000	New York	New York	10018	4096aa24-1fbc-4a3c-a927-0754fbebafcc	\N	\N	\N	\N	America/New_York	t	200	2025-07-23 13:23:43.51421	2025-07-23 13:23:43.514765	\N
821bbabb-741c-4d00-a9b2-271502fe0ce7	Austin Office	AUSTIN_OFFICE	BRANCH_OFFICE	789 Congress Avenue	Building C	Austin	Texas	78701	4096aa24-1fbc-4a3c-a927-0754fbebafcc	\N	\N	\N	\N	America/Chicago	t	150	2025-07-23 13:23:43.516229	2025-07-23 13:23:43.516644	\N
75f8e771-cb50-446a-a4e8-56b4dee83ee3	Toronto Office	TORONTO_OFFICE	BRANCH_OFFICE	100 King Street West	Floor 15	Toronto	Ontario	M5X 1C7	baea0391-295f-46a8-a1b3-eb787448fce4	\N	\N	\N	\N	America/Toronto	t	120	2025-07-23 13:23:43.517444	2025-07-23 13:23:43.517788	\N
9a4c4105-0f46-4108-b840-de3bb23e34e2	London Office	LONDON_OFFICE	BRANCH_OFFICE	25 Bank Street	Canary Wharf	London	England	E14 5JP	ec9cafc0-fdbd-4dd3-be81-db1da59f9539	\N	\N	\N	\N	Europe/London	t	300	2025-07-23 13:23:43.518757	2025-07-23 13:23:43.519403	\N
dc791dad-83aa-48cc-bcad-bb0d06aa4b68	Berlin Office	BERLIN_OFFICE	BRANCH_OFFICE	Unter den Linden 77	3rd Floor	Berlin	Berlin	10117	97bccd7c-9acb-460a-91d3-cd45b8cdec89	\N	\N	\N	\N	Europe/Berlin	t	180	2025-07-23 13:23:43.520793	2025-07-23 13:23:43.521177	\N
4d3bb390-68cb-4969-9cf6-71ad75c903b8	Dublin Office	DUBLIN_OFFICE	BRANCH_OFFICE	1 Grand Canal Square	Dublin Docklands	Dublin	Dublin	D02 P6X0	91ab2164-cc5b-43cb-a6e4-5b088eaff882	\N	\N	\N	\N	Europe/Dublin	t	100	2025-07-23 13:23:43.522089	2025-07-23 13:23:43.522471	\N
8d3a55a6-a21f-4aef-b4af-173f00640ed7	Bangalore Office	BANGALORE_OFFICE	BRANCH_OFFICE	Embassy Tech Village	Block L, Floor 7	Bangalore	Karnataka	560103	20ed62ff-0a30-4488-81e1-1a9d3bc1c242	\N	\N	\N	\N	Asia/Kolkata	t	400	2025-07-23 13:23:43.523364	2025-07-23 13:23:43.523681	\N
7f8650f4-d0a4-4d00-90f2-9bd533783dda	Singapore Office	SINGAPORE_OFFICE	BRANCH_OFFICE	1 Raffles Place	Tower 2, Level 35	Singapore	Singapore	048616	da63d6c0-b4cd-4eb9-a7e4-8f72f1e56038	\N	\N	\N	\N	Asia/Singapore	t	80	2025-07-23 13:23:43.524329	2025-07-23 13:23:43.524625	\N
2774ce59-b7c9-4298-83b9-8a818f3abee6	Tokyo Office	TOKYO_OFFICE	BRANCH_OFFICE	1-1-1 Shibuya	Shibuya Sky Building	Tokyo	Tokyo	150-0002	0dbd13d5-9893-4ab1-a7d2-f04e96e7467e	\N	\N	\N	\N	Asia/Tokyo	t	60	2025-07-23 13:23:43.525197	2025-07-23 13:23:43.525468	\N
b28f9290-5c2a-4b21-b102-d9123af6eef4	Sydney Office	SYDNEY_OFFICE	BRANCH_OFFICE	123 Collins Street	Level 45	Sydney	New South Wales	2000	6f7db1f8-fef4-40df-8ac6-1212574d2df2	\N	\N	\N	\N	Australia/Sydney	t	70	2025-07-23 13:23:43.526131	2025-07-23 13:23:43.526392	\N
ce31d5e9-3acc-4117-a2fe-c94ab0b89733	Dubai Office	DUBAI_OFFICE	BRANCH_OFFICE	Sheikh Zayed Road	Emirates Towers, Level 20	Dubai	Dubai	00000	a753b601-3a2a-417a-8a8d-f827f892675c	\N	\N	\N	\N	Asia/Dubai	t	90	2025-07-23 13:23:43.527614	2025-07-23 13:23:43.527941	\N
03cd6f48-fbcd-4ace-bc69-eba445a695d9	São Paulo Office	SAO_PAULO_OFFICE	BRANCH_OFFICE	Avenida Paulista 1000	Conjunto 101	São Paulo	São Paulo	01310-100	1a0a7816-4b43-4361-9f14-09d65e31fbd8	\N	\N	\N	\N	America/Sao_Paulo	t	110	2025-07-23 13:23:43.528544	2025-07-23 13:23:43.528815	\N
c014a035-23e2-43ca-b0b0-ae4efce18515	Remote - Global	REMOTE_GLOBAL	HOME_OFFICE	Remote Work Location	\N	Global	Global	00000	05c71caf-8563-4faf-9c84-4ffb2f353e24	\N	\N	\N	\N	UTC	t	999	2025-07-23 13:23:43.529473	2025-07-23 13:23:43.529733	\N
071bcdbe-3bac-44ae-8ea4-63150a3d6051	Chennai	CHE	BRANCH_OFFICE	Chennai Office	\N	Chennai	TamilNadu	600001	20ed62ff-0a30-4488-81e1-1a9d3bc1c242	\N	\N	\N	\N	\N	t	\N	2025-07-23 20:02:40.753278	2025-07-23 20:02:40.753282	\N
0bca2d75-b17f-46c3-ae79-48673d5d6431	Hyderabad	HYD	BRANCH_OFFICE	Hyderabad Office	\N	Hyderabad	Telangana	500001	20ed62ff-0a30-4488-81e1-1a9d3bc1c242	\N	\N	\N	\N	\N	t	\N	2025-07-23 20:02:40.759026	2025-07-23 20:02:40.759029	\N
f9adeaa4-9714-48c1-8aa2-8be6fd157023	Mumbai	MUM	BRANCH_OFFICE	Mumbai Office	\N	Mumbai	Maharashtra	400001	20ed62ff-0a30-4488-81e1-1a9d3bc1c242	\N	\N	\N	\N	\N	t	\N	2025-07-23 20:02:40.761429	2025-07-23 20:02:40.761435	\N
3249eb3b-b26c-4f1f-87b8-93439b503170	Chennai Office 2	CHN	BRANCH_OFFICE	Chennai Office	\N	Chennai	TamilNadu	600002	20ed62ff-0a30-4488-81e1-1a9d3bc1c242	\N	\N	\N	\N	\N	t	\N	2025-07-23 20:02:40.763226	2025-07-23 20:02:40.763228	\N
\.


--
-- TOC entry 3789 (class 0 OID 42188)
-- Dependencies: 212
-- Data for Name: permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.permissions (id, name, display_name, description, module, action, scope, resource_type, resource_id, is_system_permission, is_active, created_at, updated_at, created_by) FROM stdin;
389cbb7b-98ec-44be-84df-62d680b86c2c	employee_read_all	Read All Employees	View all employee records across the organization	EMPLOYEE	READ	ALL	\N	\N	t	t	2025-07-23 08:53:51.337637	2025-07-23 08:53:51.33764	\N
ee1be5be-accc-4648-af02-0902a082756c	employee_read_department	Read Department Employees	View employee records within own department	EMPLOYEE	READ	DEPARTMENT	\N	\N	t	t	2025-07-23 08:53:51.341125	2025-07-23 08:53:51.341127	\N
273784e8-fda0-4776-982b-31bafbc1b358	employee_read_own	Read Own Profile	View own employee profile	EMPLOYEE	READ	SELF	\N	\N	t	t	2025-07-23 08:53:51.342945	2025-07-23 08:53:51.342946	\N
3a7cd92a-fd4b-4ec5-9332-52075cc71d9c	employee_write_all	Manage All Employees	Create, update, delete all employee records	EMPLOYEE	READ_WRITE	ALL	\N	\N	t	t	2025-07-23 08:53:51.344732	2025-07-23 08:53:51.344734	\N
b4a7631a-05a5-4e7f-85e4-c1c402aee0a1	employee_write_own	Update Own Profile	Update own employee profile	EMPLOYEE	READ_WRITE	SELF	\N	\N	t	t	2025-07-23 08:53:51.346558	2025-07-23 08:53:51.346559	\N
0d7dd3c7-f8b9-46ce-84f6-111f69df2a96	leaves_read_all	View All Leaves	View all leave requests across organization	LEAVES	READ	ALL	\N	\N	t	t	2025-07-23 08:53:51.348353	2025-07-23 08:53:51.348355	\N
5073770d-e69a-4559-aad5-3b2766efbc0f	leaves_approve	Approve Leave Requests	Approve or reject leave requests	LEAVES	APPROVE	DEPARTMENT	\N	\N	t	t	2025-07-23 08:53:51.350746	2025-07-23 08:53:51.350748	\N
02ac2184-47a7-406e-879b-72336c95fc41	leaves_manage_own	Manage Own Leaves	Create and manage own leave requests	LEAVES	READ_WRITE	SELF	\N	\N	t	t	2025-07-23 08:53:51.352464	2025-07-23 08:53:51.352465	\N
24a11bad-2109-4123-aad2-9fa9d42ebbb7	reports_read_all	View All Reports	View all system reports and analytics	REPORTS	READ	ALL	\N	\N	t	t	2025-07-23 08:53:51.35392	2025-07-23 08:53:51.353922	\N
032a6bcd-f463-466e-bc2d-41ec0bb524bb	reports_manage	Manage Reports	Create and manage system reports	REPORTS	READ_WRITE	ALL	\N	\N	t	t	2025-07-23 08:53:51.355264	2025-07-23 08:53:51.355266	\N
2bb96d1b-2ec7-466f-a399-18e57ede997f	settings_admin	System Administration	Full system administration access	SETTINGS	ADMIN	ALL	\N	\N	t	t	2025-07-23 08:53:51.356488	2025-07-23 08:53:51.35649	\N
\.


--
-- TOC entry 3796 (class 0 OID 42469)
-- Dependencies: 219
-- Data for Name: projects; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.projects (id, name, project_code, description, client_name, client_contact_email, client_contact_phone, domain, start_date, planned_end_date, actual_end_date, project_manager_id, technical_lead_id, presales_id, sales_id, delivery_head_id, location_id, status, sow_document_url, contract_value, currency, planned_team_size, current_team_size, is_active, is_billable, created_at, updated_at, created_by) FROM stdin;
1513c3ed-843b-4c39-b88b-e430cc1cb260	Core Platform V3.0	CORE-V3	Major platform upgrade with new microservices architecture	Internal - Product Development	product@inspira.com	\N	Software Development	2025-03-25	2025-10-21	\N	\N	\N	\N	\N	\N	\N	ACTIVE	\N	2500000.00	USD	12	10	t	t	2025-07-23 13:24:42.293844	2025-07-23 13:24:42.295645	\N
55a9a7dc-71cc-4a5f-b05b-30d509c7bf60	Mobile App Redesign	MOB-RDES	Complete UI/UX overhaul of mobile applications	Internal - Design Team	design@inspira.com	\N	Mobile Development	2025-05-24	2025-11-20	\N	\N	\N	\N	\N	\N	\N	ACTIVE	\N	800000.00	USD	6	5	t	t	2025-07-23 13:24:42.302453	2025-07-23 13:24:42.303002	\N
fb7c5b99-0e88-430e-85ab-a0e008e52547	Enterprise Client Alpha Integration	ENT-ALPHA	Custom integration for large enterprise client	Alpha Corp	integration@alphacorp.com	\N	Enterprise Integration	2025-06-08	2025-10-06	\N	\N	\N	\N	\N	\N	\N	ACTIVE	\N	1500000.00	USD	8	7	t	t	2025-07-23 13:24:42.308728	2025-07-23 13:24:42.309545	\N
8811bb98-3329-400f-a6a2-b11b0d13a0f6	Cloud Infrastructure Migration	CLOUD-MIG	Migration from on-premise to AWS cloud infrastructure	Internal - Infrastructure	infra@inspira.com	\N	Infrastructure	2025-05-09	2025-09-21	\N	\N	\N	\N	\N	\N	\N	ACTIVE	\N	750000.00	USD	5	4	t	t	2025-07-23 13:24:42.320654	2025-07-23 13:24:42.321952	\N
6957faad-ba6d-455d-b58c-df4388ea92ee	API V2 Migration	API-V2	Migration from REST API v1 to GraphQL-based API v2	Internal - Platform Team	platform@inspira.com	\N	API Development	2025-01-04	2025-06-23	2025-06-28	\N	\N	\N	\N	\N	\N	COMPLETED	\N	450000.00	USD	4	0	t	t	2025-07-23 13:24:42.32676	2025-07-23 13:24:42.32725	\N
e4a298fa-3e2a-43be-87d4-1e9976063b8a	Global Expansion - EMEA	EMEA-EXP	Market expansion strategy for European markets	Internal - Business Development	bizdev@inspira.com	\N	Business Strategy	2025-08-22	2026-04-19	\N	\N	\N	\N	\N	\N	\N	PLANNING	\N	600000.00	USD	3	0	t	t	2025-07-23 13:24:42.33104	2025-07-23 13:24:42.331406	\N
c581d6fc-ded7-40ee-b939-f04d1ad6af98	Blockchain Integration R&D	BLOCK-RD	Research and development for blockchain-based solutions	Internal - Research	research@inspira.com	\N	Blockchain	2025-02-23	\N	\N	\N	\N	\N	\N	\N	\N	ON_HOLD	\N	800000.00	USD	4	0	t	t	2025-07-23 13:24:42.332729	2025-07-23 13:24:42.33299	\N
\.


--
-- TOC entry 3806 (class 0 OID 50535)
-- Dependencies: 229
-- Data for Name: punch_records; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.punch_records (punch_id, employee_id, shift_mapping_id, lat, long, remote_ip, date, punch_in, punch_out, total_hours, expected_lat, expected_long, location_validation_status, distance_from_office, geo_fence_radius, work_location_id, device_type, device_info, punch_status, validation_notes, regular_hours, overtime_hours, break_time_taken, is_late, is_early_out, is_holiday, is_weekend, audit_log, created_at, updated_at, created_by_id) FROM stdin;
\.


--
-- TOC entry 3791 (class 0 OID 42278)
-- Dependencies: 214
-- Data for Name: resource_permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.resource_permissions (id, user_id, permission_id, resource_type, resource_id, is_granted, conditions, effective_from, effective_to, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- TOC entry 3790 (class 0 OID 42246)
-- Dependencies: 213
-- Data for Name: role_permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.role_permissions (id, role_id, permission_id, is_granted, is_inherited, context_restrictions, effective_from, effective_to, is_active, created_at, updated_at, created_by) FROM stdin;
590774c2-4ee6-4456-91e2-831438131b7f	6e107ee3-f133-445c-9d4c-8858ded7068f	3a7cd92a-fd4b-4ec5-9332-52075cc71d9c	t	f	\N	\N	\N	t	2025-07-23 08:53:51.388204	2025-07-23 08:53:51.388207	\N
82e23147-8617-4310-828a-53dc52729e03	6e107ee3-f133-445c-9d4c-8858ded7068f	0d7dd3c7-f8b9-46ce-84f6-111f69df2a96	t	f	\N	\N	\N	t	2025-07-23 08:53:51.388211	2025-07-23 08:53:51.388211	\N
acb154b0-4d74-4a11-82f0-bb4a99caf39e	6e107ee3-f133-445c-9d4c-8858ded7068f	5073770d-e69a-4559-aad5-3b2766efbc0f	t	f	\N	\N	\N	t	2025-07-23 08:53:51.388214	2025-07-23 08:53:51.388214	\N
8de7460f-727b-4d41-825c-adfc5db4691e	6e107ee3-f133-445c-9d4c-8858ded7068f	24a11bad-2109-4123-aad2-9fa9d42ebbb7	t	f	\N	\N	\N	t	2025-07-23 08:53:51.388217	2025-07-23 08:53:51.388217	\N
4abd1418-7c7d-4feb-b97f-d3a0ac5f75f3	6e107ee3-f133-445c-9d4c-8858ded7068f	032a6bcd-f463-466e-bc2d-41ec0bb524bb	t	f	\N	\N	\N	t	2025-07-23 08:53:51.38822	2025-07-23 08:53:51.38822	\N
43d1316f-309b-461b-827f-252ee7ea993e	6e107ee3-f133-445c-9d4c-8858ded7068f	2bb96d1b-2ec7-466f-a399-18e57ede997f	t	f	\N	\N	\N	t	2025-07-23 08:53:51.388223	2025-07-23 08:53:51.388224	\N
dd064792-7ca4-4657-a15d-57064fbe834c	f970b583-f0b1-4945-a120-378a510b22b7	ee1be5be-accc-4648-af02-0902a082756c	t	f	\N	\N	\N	t	2025-07-23 08:53:51.397555	2025-07-23 08:53:51.397557	\N
fd09e773-e566-4226-b6f1-f38f368c25c5	f970b583-f0b1-4945-a120-378a510b22b7	5073770d-e69a-4559-aad5-3b2766efbc0f	t	f	\N	\N	\N	t	2025-07-23 08:53:51.397561	2025-07-23 08:53:51.397561	\N
e5891a41-bd85-426b-9dd0-4cc21e1752ae	5b95a047-66bb-499e-8b71-e51633bbcf8f	ee1be5be-accc-4648-af02-0902a082756c	t	f	\N	\N	\N	t	2025-07-23 08:53:51.418773	2025-07-23 08:53:51.418776	\N
59e855a5-edf1-4ed2-aed0-879c486529ef	c521b751-a0e8-495b-b89a-77fec6c9281e	273784e8-fda0-4776-982b-31bafbc1b358	t	f	\N	\N	\N	t	2025-07-23 08:53:51.433168	2025-07-23 08:53:51.433172	\N
6e2de922-6dfc-41fb-a24d-fc146398f25b	c521b751-a0e8-495b-b89a-77fec6c9281e	b4a7631a-05a5-4e7f-85e4-c1c402aee0a1	t	f	\N	\N	\N	t	2025-07-23 08:53:51.433176	2025-07-23 08:53:51.433177	\N
6be1b5ae-0489-48dc-9993-5a218f7f6da0	c521b751-a0e8-495b-b89a-77fec6c9281e	02ac2184-47a7-406e-879b-72336c95fc41	t	f	\N	\N	\N	t	2025-07-23 08:53:51.433181	2025-07-23 08:53:51.433181	\N
2f4a7407-164c-4664-a167-3d11bd667b88	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	389cbb7b-98ec-44be-84df-62d680b86c2c	t	f	\N	\N	\N	t	2025-07-23 09:21:37.738704	2025-07-23 09:21:37.738707	\N
9ffccdad-c62a-44e1-b47b-d083a648635b	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	3a7cd92a-fd4b-4ec5-9332-52075cc71d9c	t	f	\N	\N	\N	t	2025-07-23 09:21:37.745467	2025-07-23 09:21:37.74547	\N
7aa3f08c-686d-40ca-a699-42f0caa0c480	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	0d7dd3c7-f8b9-46ce-84f6-111f69df2a96	t	f	\N	\N	\N	t	2025-07-23 09:21:37.759237	2025-07-23 09:21:37.75924	\N
f7629cdd-5795-4888-bd7f-c1cf9d1e08e9	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	5073770d-e69a-4559-aad5-3b2766efbc0f	t	f	\N	\N	\N	t	2025-07-23 09:21:37.762885	2025-07-23 09:21:37.762887	\N
001122f8-290c-4ff5-aff1-9a083048d2bf	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	02ac2184-47a7-406e-879b-72336c95fc41	t	f	\N	\N	\N	t	2025-07-23 09:21:37.771905	2025-07-23 09:21:37.771908	\N
f2d4b8ee-16dd-4032-b60c-7d1c5d98c423	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	24a11bad-2109-4123-aad2-9fa9d42ebbb7	t	f	\N	\N	\N	t	2025-07-23 09:21:37.775829	2025-07-23 09:21:37.775832	\N
099f414e-3d14-4bdf-b654-2f661cab9bf3	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	032a6bcd-f463-466e-bc2d-41ec0bb524bb	t	f	\N	\N	\N	t	2025-07-23 09:21:37.777768	2025-07-23 09:21:37.777769	\N
de8dc4f9-d1cd-4840-b3aa-250da83d2bc3	0cb6bab3-6df4-41cd-ae02-23581ff2cb98	2bb96d1b-2ec7-466f-a399-18e57ede997f	t	f	\N	\N	\N	t	2025-07-23 09:21:37.780113	2025-07-23 09:21:37.780115	\N
eaba6e21-c295-4a03-85de-ba3d7863c786	b5442ce4-f3a1-43ca-945a-5ce9012659ef	389cbb7b-98ec-44be-84df-62d680b86c2c	t	f	\N	\N	\N	t	2025-07-23 09:21:37.78262	2025-07-23 09:21:37.782621	\N
6d46b1f9-27ce-49c7-87f2-2821fa27aca6	b5442ce4-f3a1-43ca-945a-5ce9012659ef	0d7dd3c7-f8b9-46ce-84f6-111f69df2a96	t	f	\N	\N	\N	t	2025-07-23 09:21:37.783807	2025-07-23 09:21:37.783808	\N
2575dfca-0acb-4467-bf28-5c70a0d8811f	b5442ce4-f3a1-43ca-945a-5ce9012659ef	24a11bad-2109-4123-aad2-9fa9d42ebbb7	t	f	\N	\N	\N	t	2025-07-23 09:21:37.784985	2025-07-23 09:21:37.784987	\N
94628e7b-f927-4af1-96fb-3f5d4a2baab7	31554825-169d-4db8-8063-9f4a69224dc6	389cbb7b-98ec-44be-84df-62d680b86c2c	t	f	\N	\N	\N	t	2025-07-23 09:21:37.793772	2025-07-23 09:21:37.793774	\N
1d6da123-12f8-4726-bb02-277c375052f4	31554825-169d-4db8-8063-9f4a69224dc6	0d7dd3c7-f8b9-46ce-84f6-111f69df2a96	t	f	\N	\N	\N	t	2025-07-23 09:21:37.794807	2025-07-23 09:21:37.794809	\N
eebef4d8-6307-498e-ac1e-c4841aa6064b	31554825-169d-4db8-8063-9f4a69224dc6	24a11bad-2109-4123-aad2-9fa9d42ebbb7	t	f	\N	\N	\N	t	2025-07-23 09:21:37.796114	2025-07-23 09:21:37.796116	\N
\.


--
-- TOC entry 3788 (class 0 OID 42163)
-- Dependencies: 211
-- Data for Name: roles; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.roles (id, name, display_name, description, role_type, parent_role_id, is_system_role, is_active, created_at, updated_at, created_by) FROM stdin;
6e107ee3-f133-445c-9d4c-8858ded7068f	super_admin	Super Administrator	Full system access with all permissions	SUPER_ADMIN	\N	t	t	2025-07-23 08:53:51.384274	2025-07-23 08:53:51.384277	\N
f970b583-f0b1-4945-a120-378a510b22b7	department_manager	Department Manager	Manage department employees and operations	MANAGER	\N	t	t	2025-07-23 08:53:51.396578	2025-07-23 08:53:51.396581	\N
5b95a047-66bb-499e-8b71-e51633bbcf8f	team_lead	Team Lead	Lead team members and basic management	TEAM_LEAD	\N	t	t	2025-07-23 08:53:51.411184	2025-07-23 08:53:51.411627	\N
c521b751-a0e8-495b-b89a-77fec6c9281e	employee	Employee	Standard employee with basic access	EMPLOYEE	\N	t	t	2025-07-23 08:53:51.428943	2025-07-23 08:53:51.428947	\N
0cb6bab3-6df4-41cd-ae02-23581ff2cb98	hr_manager	HR Manager	Senior HR manager with comprehensive access to all HRMS modules	HR_MANAGER	\N	t	t	2025-07-23 09:21:37.730095	2025-07-23 09:21:37.730098	\N
b5442ce4-f3a1-43ca-945a-5ce9012659ef	hr_coordinator	HR Coordinator	HR coordinator with read access and limited management permissions	HR	\N	t	t	2025-07-23 09:21:37.781314	2025-07-23 09:21:37.781315	\N
31554825-169d-4db8-8063-9f4a69224dc6	hr_executive	HR Executive	Junior HR role with essential read access	HR	\N	t	t	2025-07-23 09:21:37.792028	2025-07-23 09:21:37.792031	\N
\.


--
-- TOC entry 3804 (class 0 OID 50476)
-- Dependencies: 227
-- Data for Name: roster_entries; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.roster_entries (id, roster_submission_id, employee_id, shift_id, location_id, roster_date, shift_code, original_data, is_processed, processing_error, effective_from, effective_to, is_week_off, is_holiday, is_manual_override, created_at, updated_at) FROM stdin;
\.


--
-- TOC entry 3805 (class 0 OID 50518)
-- Dependencies: 228
-- Data for Name: roster_processing_logs; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.roster_processing_logs (id, roster_submission_id, step, message, level, context_data, logged_at) FROM stdin;
\.


--
-- TOC entry 3803 (class 0 OID 50449)
-- Dependencies: 226
-- Data for Name: roster_submissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.roster_submissions (id, title, description, roster_start_date, roster_end_date, original_filename, file_size, total_rows, total_employees, status, validation_errors, processing_logs, successful_entries, failed_entries, week_off_config, submitted_by_id, submitted_at, processed_by_id, processed_at, created_at, updated_at, is_active) FROM stdin;
\.


--
-- TOC entry 3800 (class 0 OID 49348)
-- Dependencies: 223
-- Data for Name: shift_schedule_uploads; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.shift_schedule_uploads (id, file_id, schedule_month, schedule_year, schedule_period, total_employees, total_assignments, successful_assignments, failed_assignments, validation_errors, validation_warnings, import_status, import_started_at, import_completed_at, import_error, uploaded_by, processed_by, created_at, updated_at) FROM stdin;
74ce2da6-c849-457b-a5fc-4f18d69ac46d	4100ce16-5087-42eb-accb-e2d738273219	\N	\N	\N	\N	\N	\N	\N	\N	\N	pending	\N	\N	\N	64cea40a-2216-4764-b99b-ede3f66291a0	\N	2025-07-24 04:21:25.818701	2025-07-24 04:21:25.818705
\.


--
-- TOC entry 3801 (class 0 OID 50099)
-- Dependencies: 224
-- Data for Name: shifts; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.shifts (id, name, code, description, start_time, duration_hours, end_time, is_overnight, is_active, is_default, break_duration_minutes, meal_break_duration_minutes, shift_type, color_code, created_at, updated_at, created_by_id, updated_by_id) FROM stdin;
b66480c8-fd49-4151-9a3c-e479d817f35f	Morning	Morning	Morning shift (6:00 AM - 3:00 PM)	06:00:00	9	15:00:00	f	t	f	0	0	REGULAR	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
b383fe25-e01a-486a-8328-c756737210c1	General	General	General shift (9:00 AM - 6:00 PM)	09:00:00	9	18:00:00	f	t	f	0	0	REGULAR	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
b8b85500-d991-437e-bec5-ef461211563a	Noon	Noon	Noon shift (12:00 PM - 9:00 PM)	12:00:00	9	21:00:00	f	t	f	0	0	REGULAR	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
9d1d2276-6964-469a-b4a5-6eee6ea5e438	Afternoon	Afternoon	Afternoon shift (2:00 PM - 11:00 PM)	14:00:00	9	23:00:00	f	t	f	0	0	REGULAR	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
b951c1c2-e953-40c8-a5e5-afce36bc09c8	Evening	Evening	Evening shift (6:00 PM - 3:00 AM +1 day)	18:00:00	9	03:00:00	t	t	f	0	0	NIGHT	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
17592385-3684-41b5-b188-4ee5261bdbdd	Night	Night	Night shift (9:00 PM - 6:00 AM +1 day)	21:00:00	9	06:00:00	t	t	f	0	0	NIGHT	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
48468e20-a2b5-488e-abe6-55e9353ac7c9	Work Off	WO	Work Off / Day Off	00:00:00	0	00:00:00	f	t	f	0	0	OFF	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
e1c1833f-6dda-4077-b78b-de8fb3bee19c	Holiday	Holiday	Public Holiday	00:00:00	0	00:00:00	f	t	f	0	0	OFF	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
98244d49-9937-4585-8630-a6da85c94374	Compensatory Off	Comp OFF	Compensatory Off Day	00:00:00	0	00:00:00	f	t	f	0	0	OFF	#3498db	2025-07-24 10:45:05.678195	2025-07-24 10:45:05.678195	\N	\N
\.


--
-- TOC entry 3799 (class 0 OID 49311)
-- Dependencies: 222
-- Data for Name: uploaded_files; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.uploaded_files (id, original_filename, stored_filename, file_hash, file_path, relative_path, category, mime_type, file_extension, size_bytes, size_mb, uploaded_by, uploaded_at, is_valid, is_processed, processing_status, processing_error, processed_at, processed_by, is_active, deleted_at, deleted_by, deletion_reason, created_at, updated_at, file_metadata) FROM stdin;
4100ce16-5087-42eb-accb-e2d738273219	shift-masked.xlsx	shifts_20250724_09h51m25s_629ef087_32fd67f091b5_shift-masked.xlsx	32fd67f091b5	/home/osboxes/workspace/hrms-portal/Inspira-HRMS-BE/media/shifts/shifts_20250724_09h51m25s_629ef087_32fd67f091b5_shift-masked.xlsx	shifts/shifts_20250724_09h51m25s_629ef087_32fd67f091b5_shift-masked.xlsx	shifts	application/vnd.openxmlformats-officedocument.spreadsheetml.sheet	.xlsx	14174	0.01	64cea40a-2216-4764-b99b-ede3f66291a0	2025-07-24 04:21:25.775098	t	f	\N	\N	\N	\N	t	\N	\N	\N	2025-07-24 04:21:25.775102	2025-07-24 04:21:25.775104	{"description": "", "upload_method": "admin_portal", "client_info": "Admin Portal File Upload"}
\.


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


-- Completed on 2025-07-25 16:14:56 IST

--
-- PostgreSQL database dump complete
--

