--
-- PostgreSQL database dump
--

-- Dumped from database version 14.18 (Ubuntu 14.18-0ubuntu0.22.04.1)
-- Dumped by pg_dump version 14.18 (Ubuntu 14.18-0ubuntu0.22.04.1)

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
    'SETTINGS'
);


ALTER TYPE public.moduleenum OWNER TO postgres;

--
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
    'SUPER_ADMIN'
);


ALTER TYPE public.roletypeenum OWNER TO postgres;

--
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
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO postgres;

--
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
-- Name: employees; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.employees (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    employee_id character varying(50) NOT NULL,
    employee_number character varying(20),
    title character varying(10),
    first_name character varying(100) NOT NULL,
    middle_name character varying(100),
    last_name character varying(100) NOT NULL,
    suffix character varying(10),
    preferred_name character varying(100),
    email character varying(255) NOT NULL,
    personal_email character varying(255),
    phone character varying(20),
    mobile character varying(20),
    emergency_contact_name character varying(200),
    emergency_contact_phone character varying(20),
    emergency_contact_relation character varying(50),
    username character varying(100) NOT NULL,
    password_hash character varying(255),
    is_password_set boolean DEFAULT false NOT NULL,
    password_reset_token character varying(255),
    password_reset_expires timestamp without time zone,
    last_login timestamp without time zone,
    login_attempts integer DEFAULT 0 NOT NULL,
    is_locked boolean DEFAULT false NOT NULL,
    date_of_birth date,
    gender public.genderenum,
    marital_status public.maritalstatusenum,
    nationality character varying(100),
    date_joined date NOT NULL,
    date_of_confirmation date,
    employment_type public.employmenttypeenum DEFAULT 'FULL_TIME'::public.employmenttypeenum NOT NULL,
    status public.employeestatusenum DEFAULT 'ACTIVE'::public.employeestatusenum NOT NULL,
    termination_date date,
    termination_reason text,
    notice_period_days integer DEFAULT 30 NOT NULL,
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
    is_remote_eligible boolean DEFAULT false NOT NULL,
    work_from_home_days integer DEFAULT 0 NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    is_admin boolean DEFAULT false NOT NULL,
    is_hr boolean DEFAULT false NOT NULL,
    is_manager boolean DEFAULT false NOT NULL,
    bio text,
    profile_picture_url character varying(500),
    linkedin_url character varying(500),
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    created_by uuid
);


ALTER TABLE public.employees OWNER TO postgres;

--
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
-- Name: user_roles; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.user_roles (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    user_id uuid NOT NULL,
    role_id uuid NOT NULL,
    context_type public.contexttypeenum,
    context_id character varying(100),
    effective_from timestamp without time zone,
    effective_to timestamp without time zone,
    is_active boolean DEFAULT true NOT NULL,
    is_primary boolean DEFAULT false NOT NULL,
    assigned_at timestamp without time zone DEFAULT now() NOT NULL,
    assigned_by uuid,
    revoked_at timestamp without time zone,
    revoked_by uuid
);


ALTER TABLE public.user_roles OWNER TO postgres;

--
-- Name: users; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.users (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    employee_id character varying(50) NOT NULL,
    email character varying(255) NOT NULL,
    username character varying(100) NOT NULL,
    full_name character varying(200) NOT NULL,
    password_hash character varying(255) NOT NULL,
    status public.userstatusenum DEFAULT 'ACTIVE'::public.userstatusenum NOT NULL,
    department_id uuid,
    manager_id uuid,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone DEFAULT now() NOT NULL,
    last_login timestamp without time zone,
    created_by uuid
);


ALTER TABLE public.users OWNER TO postgres;

--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.alembic_version (version_num) FROM stdin;
002
\.


--
-- Data for Name: audit_logs; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.audit_logs (id, user_id, action, resource_type, resource_id, module, permission_checked, result, details, ip_address, user_agent, "timestamp") FROM stdin;
\.


--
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
\.


--
-- Data for Name: departments; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.departments (id, name, code, description, parent_department_id, department_head_id, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: employees; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.employees (id, employee_id, employee_number, title, first_name, middle_name, last_name, suffix, preferred_name, email, personal_email, phone, mobile, emergency_contact_name, emergency_contact_phone, emergency_contact_relation, username, password_hash, is_password_set, password_reset_token, password_reset_expires, last_login, login_attempts, is_locked, date_of_birth, gender, marital_status, nationality, date_joined, date_of_confirmation, employment_type, status, termination_date, termination_reason, notice_period_days, department_id, grade_id, base_location_id, current_project_id, manager_l1_id, manager_l2_id, hr_partner_id, job_title, job_description, skills, certifications, is_remote_eligible, work_from_home_days, is_active, is_admin, is_hr, is_manager, bio, profile_picture_url, linkedin_url, created_at, updated_at, created_by) FROM stdin;
64cea40a-2216-4764-b99b-ede3f66291a0	ADMIN001	\N	\N	Super	\N	Administrator	\N	\N	admin@inspira.com	\N	\N	\N	\N	\N	\N	admin	$2b$12$BzR1D4pr4AufuRQlRapdk.zndillKSoIT9x.NE4nQxDKz7rjI/OtK	t	\N	\N	2025-07-23 04:42:44.389169	0	f	\N	\N	\N	\N	2025-07-23	\N	FULL_TIME	ACTIVE	\N	\N	30	\N	\N	\N	\N	\N	\N	\N	System Administrator	\N	\N	\N	f	0	t	t	f	f	\N	\N	\N	2025-07-23 04:31:28.57319	2025-07-23 04:42:44.390482	\N
\.


--
-- Data for Name: grades; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.grades (id, name, code, level, description, min_salary, max_salary, currency, parent_grade_id, sort_order, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: locations; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.locations (id, name, location_code, location_type, address_line1, address_line2, city, state, postal_code, country_id, latitude, longitude, phone, email, timezone, is_active, capacity, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.permissions (id, name, display_name, description, module, action, scope, resource_type, resource_id, is_system_permission, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: projects; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.projects (id, name, project_code, description, client_name, client_contact_email, client_contact_phone, domain, start_date, planned_end_date, actual_end_date, project_manager_id, technical_lead_id, presales_id, sales_id, delivery_head_id, location_id, status, sow_document_url, contract_value, currency, planned_team_size, current_team_size, is_active, is_billable, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: resource_permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.resource_permissions (id, user_id, permission_id, resource_type, resource_id, is_granted, conditions, effective_from, effective_to, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: role_permissions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.role_permissions (id, role_id, permission_id, is_granted, is_inherited, context_restrictions, effective_from, effective_to, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: roles; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.roles (id, name, display_name, description, role_type, parent_role_id, is_system_role, is_active, created_at, updated_at, created_by) FROM stdin;
\.


--
-- Data for Name: user_roles; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.user_roles (id, user_id, role_id, context_type, context_id, effective_from, effective_to, is_active, is_primary, assigned_at, assigned_by, revoked_at, revoked_by) FROM stdin;
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.users (id, employee_id, email, username, full_name, password_hash, status, department_id, manager_id, created_at, updated_at, last_login, created_by) FROM stdin;
b9d796ea-f6d5-49a8-b463-33096180aea0	ADMIN001	admin@inspira.com	admin	Super Administrator	$2b$12$BzR1D4pr4AufuRQlRapdk.zndillKSoIT9x.NE4nQxDKz7rjI/OtK	ACTIVE	\N	\N	2025-07-23 04:31:28.569184	2025-07-23 04:31:28.569188	\N	\N
\.


--
-- Name: permissions _permission_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT _permission_unique UNIQUE (module, action, scope, resource_type, resource_id);


--
-- Name: resource_permissions _resource_permission_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT _resource_permission_unique UNIQUE (user_id, permission_id, resource_type, resource_id);


--
-- Name: role_permissions _role_permission_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT _role_permission_unique UNIQUE (role_id, permission_id);


--
-- Name: user_roles _user_role_context_unique; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT _user_role_context_unique UNIQUE (user_id, role_id, context_type, context_id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: countries countries_iso_code_2_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_iso_code_2_key UNIQUE (iso_code_2);


--
-- Name: countries countries_iso_code_3_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_iso_code_3_key UNIQUE (iso_code_3);


--
-- Name: countries countries_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT countries_pkey PRIMARY KEY (id);


--
-- Name: departments departments_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_code_key UNIQUE (code);


--
-- Name: departments departments_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT departments_pkey PRIMARY KEY (id);


--
-- Name: employees employees_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_email_key UNIQUE (email);


--
-- Name: employees employees_employee_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_employee_id_key UNIQUE (employee_id);


--
-- Name: employees employees_employee_number_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_employee_number_key UNIQUE (employee_number);


--
-- Name: employees employees_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_pkey PRIMARY KEY (id);


--
-- Name: employees employees_username_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_username_key UNIQUE (username);


--
-- Name: grades grades_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT grades_code_key UNIQUE (code);


--
-- Name: grades grades_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT grades_pkey PRIMARY KEY (id);


--
-- Name: locations locations_location_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_location_code_key UNIQUE (location_code);


--
-- Name: locations locations_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_pkey PRIMARY KEY (id);


--
-- Name: permissions permissions_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_name_key UNIQUE (name);


--
-- Name: permissions permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_pkey PRIMARY KEY (id);


--
-- Name: projects projects_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_pkey PRIMARY KEY (id);


--
-- Name: projects projects_project_code_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_project_code_key UNIQUE (project_code);


--
-- Name: resource_permissions resource_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT resource_permissions_pkey PRIMARY KEY (id);


--
-- Name: role_permissions role_permissions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_pkey PRIMARY KEY (id);


--
-- Name: roles roles_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_name_key UNIQUE (name);


--
-- Name: roles roles_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_pkey PRIMARY KEY (id);


--
-- Name: user_roles user_roles_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_pkey PRIMARY KEY (id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_employee_id_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_employee_id_key UNIQUE (employee_id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- Name: ix_audit_log_resource; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_log_resource ON public.audit_logs USING btree (resource_type, resource_id);


--
-- Name: ix_audit_log_user_action; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_log_user_action ON public.audit_logs USING btree (user_id, action);


--
-- Name: ix_audit_logs_action; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_logs_action ON public.audit_logs USING btree (action);


--
-- Name: ix_audit_logs_timestamp; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_logs_timestamp ON public.audit_logs USING btree ("timestamp");


--
-- Name: ix_countries_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_countries_name ON public.countries USING btree (name);


--
-- Name: ix_departments_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_departments_name ON public.departments USING btree (name);


--
-- Name: ix_employee_date_joined; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_date_joined ON public.employees USING btree (date_joined);


--
-- Name: ix_employee_department; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_department ON public.employees USING btree (department_id);


--
-- Name: ix_employee_full_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_full_name ON public.employees USING btree (first_name, last_name);


--
-- Name: ix_employee_manager; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_manager ON public.employees USING btree (manager_l1_id);


--
-- Name: ix_employee_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employee_status ON public.employees USING btree (status);


--
-- Name: ix_employees_email; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employees_email ON public.employees USING btree (email);


--
-- Name: ix_employees_employee_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employees_employee_id ON public.employees USING btree (employee_id);


--
-- Name: ix_employees_username; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_employees_username ON public.employees USING btree (username);


--
-- Name: ix_grades_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_grades_name ON public.grades USING btree (name);


--
-- Name: ix_locations_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_locations_name ON public.locations USING btree (name);


--
-- Name: ix_permission_module_action; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permission_module_action ON public.permissions USING btree (module, action);


--
-- Name: ix_permission_scope; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permission_scope ON public.permissions USING btree (scope);


--
-- Name: ix_permissions_module; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permissions_module ON public.permissions USING btree (module);


--
-- Name: ix_permissions_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_permissions_name ON public.permissions USING btree (name);


--
-- Name: ix_projects_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_projects_name ON public.projects USING btree (name);


--
-- Name: ix_resource_permission_type; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_resource_permission_type ON public.resource_permissions USING btree (resource_type, resource_id);


--
-- Name: ix_resource_permission_user; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_resource_permission_user ON public.resource_permissions USING btree (user_id, is_active);


--
-- Name: ix_role_permission_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_role_permission_active ON public.role_permissions USING btree (role_id, is_active);


--
-- Name: ix_role_permission_granted; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_role_permission_granted ON public.role_permissions USING btree (is_granted);


--
-- Name: ix_roles_name; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_roles_name ON public.roles USING btree (name);


--
-- Name: ix_user_role_active; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_user_role_active ON public.user_roles USING btree (user_id, is_active);


--
-- Name: ix_user_role_context; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_user_role_context ON public.user_roles USING btree (context_type, context_id);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_employee_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_users_employee_id ON public.users USING btree (employee_id);


--
-- Name: ix_users_username; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_users_username ON public.users USING btree (username);


--
-- Name: audit_logs audit_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: employees employees_base_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_base_location_id_fkey FOREIGN KEY (base_location_id) REFERENCES public.locations(id);


--
-- Name: employees employees_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.employees(id);


--
-- Name: employees employees_current_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_current_project_id_fkey FOREIGN KEY (current_project_id) REFERENCES public.projects(id);


--
-- Name: employees employees_department_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_department_id_fkey FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: employees employees_grade_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_grade_id_fkey FOREIGN KEY (grade_id) REFERENCES public.grades(id);


--
-- Name: employees employees_hr_partner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_hr_partner_id_fkey FOREIGN KEY (hr_partner_id) REFERENCES public.employees(id);


--
-- Name: employees employees_manager_l1_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_manager_l1_id_fkey FOREIGN KEY (manager_l1_id) REFERENCES public.employees(id);


--
-- Name: employees employees_manager_l2_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.employees
    ADD CONSTRAINT employees_manager_l2_id_fkey FOREIGN KEY (manager_l2_id) REFERENCES public.employees(id);


--
-- Name: countries fk_countries_created_by; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.countries
    ADD CONSTRAINT fk_countries_created_by FOREIGN KEY (created_by) REFERENCES public.employees(id);


--
-- Name: departments fk_departments_created_by; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT fk_departments_created_by FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: departments fk_departments_department_head_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT fk_departments_department_head_id FOREIGN KEY (department_head_id) REFERENCES public.users(id);


--
-- Name: departments fk_departments_parent_department_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.departments
    ADD CONSTRAINT fk_departments_parent_department_id FOREIGN KEY (parent_department_id) REFERENCES public.departments(id);


--
-- Name: grades fk_grades_created_by; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT fk_grades_created_by FOREIGN KEY (created_by) REFERENCES public.employees(id);


--
-- Name: locations fk_locations_created_by; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT fk_locations_created_by FOREIGN KEY (created_by) REFERENCES public.employees(id);


--
-- Name: projects fk_projects_created_by; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT fk_projects_created_by FOREIGN KEY (created_by) REFERENCES public.employees(id);


--
-- Name: projects fk_projects_delivery_head; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT fk_projects_delivery_head FOREIGN KEY (delivery_head_id) REFERENCES public.employees(id);


--
-- Name: projects fk_projects_presales; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT fk_projects_presales FOREIGN KEY (presales_id) REFERENCES public.employees(id);


--
-- Name: projects fk_projects_project_manager; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT fk_projects_project_manager FOREIGN KEY (project_manager_id) REFERENCES public.employees(id);


--
-- Name: projects fk_projects_sales; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT fk_projects_sales FOREIGN KEY (sales_id) REFERENCES public.employees(id);


--
-- Name: projects fk_projects_technical_lead; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT fk_projects_technical_lead FOREIGN KEY (technical_lead_id) REFERENCES public.employees(id);


--
-- Name: users fk_users_created_by; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_created_by FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: users fk_users_department_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_department_id FOREIGN KEY (department_id) REFERENCES public.departments(id);


--
-- Name: users fk_users_manager_id; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT fk_users_manager_id FOREIGN KEY (manager_id) REFERENCES public.users(id);


--
-- Name: grades grades_parent_grade_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.grades
    ADD CONSTRAINT grades_parent_grade_id_fkey FOREIGN KEY (parent_grade_id) REFERENCES public.grades(id);


--
-- Name: locations locations_country_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.locations
    ADD CONSTRAINT locations_country_id_fkey FOREIGN KEY (country_id) REFERENCES public.countries(id);


--
-- Name: permissions permissions_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.permissions
    ADD CONSTRAINT permissions_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: projects projects_location_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_location_id_fkey FOREIGN KEY (location_id) REFERENCES public.locations(id);


--
-- Name: resource_permissions resource_permissions_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT resource_permissions_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: resource_permissions resource_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT resource_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permissions(id);


--
-- Name: resource_permissions resource_permissions_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.resource_permissions
    ADD CONSTRAINT resource_permissions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: role_permissions role_permissions_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: role_permissions role_permissions_permission_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_permission_id_fkey FOREIGN KEY (permission_id) REFERENCES public.permissions(id);


--
-- Name: role_permissions role_permissions_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.role_permissions
    ADD CONSTRAINT role_permissions_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: roles roles_created_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_created_by_fkey FOREIGN KEY (created_by) REFERENCES public.users(id);


--
-- Name: roles roles_parent_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.roles
    ADD CONSTRAINT roles_parent_role_id_fkey FOREIGN KEY (parent_role_id) REFERENCES public.roles(id);


--
-- Name: user_roles user_roles_assigned_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_assigned_by_fkey FOREIGN KEY (assigned_by) REFERENCES public.users(id);


--
-- Name: user_roles user_roles_revoked_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_revoked_by_fkey FOREIGN KEY (revoked_by) REFERENCES public.users(id);


--
-- Name: user_roles user_roles_role_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_role_id_fkey FOREIGN KEY (role_id) REFERENCES public.roles(id);


--
-- Name: user_roles user_roles_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.user_roles
    ADD CONSTRAINT user_roles_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- PostgreSQL database dump complete
--

