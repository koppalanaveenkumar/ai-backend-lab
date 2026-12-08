--
-- PostgreSQL database dump
--

\restrict KYM5lKBoIZZloln7ex0mh3AofLOQahUD7DxKPdNe3mvlheNpZfiPklWJRUpdHPR

-- Dumped from database version 16.16 (Debian 16.16-1.pgdg12+1)
-- Dumped by pg_dump version 16.16 (Debian 16.16-1.pgdg12+1)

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
-- Name: vector; Type: EXTENSION; Schema: -; Owner: -
--

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;


--
-- Name: EXTENSION vector; Type: COMMENT; Schema: -; Owner: -
--

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: bench; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.bench (
    id integer NOT NULL,
    embedding public.vector(384)
);


--
-- Name: bench_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.bench_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: bench_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.bench_id_seq OWNED BY public.bench.id;


--
-- Name: doc_chunks; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.doc_chunks (
    id integer NOT NULL,
    source text NOT NULL,
    page integer NOT NULL,
    chunk_index integer NOT NULL,
    content text NOT NULL,
    embedding public.vector(384) NOT NULL,
    document_id uuid
);


--
-- Name: doc_chunks_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.doc_chunks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- Name: doc_chunks_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.doc_chunks_id_seq OWNED BY public.doc_chunks.id;


--
-- Name: documents; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.documents (
    id uuid NOT NULL,
    filename text NOT NULL,
    path text NOT NULL,
    status text NOT NULL,
    chunk_count integer,
    error text,
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    owner_id uuid,
    visibility text DEFAULT 'private'::text NOT NULL
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.users (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    email text NOT NULL,
    name text NOT NULL,
    role text NOT NULL
);


--
-- Name: bench id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bench ALTER COLUMN id SET DEFAULT nextval('public.bench_id_seq'::regclass);


--
-- Name: doc_chunks id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.doc_chunks ALTER COLUMN id SET DEFAULT nextval('public.doc_chunks_id_seq'::regclass);


--
-- Name: bench bench_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.bench
    ADD CONSTRAINT bench_pkey PRIMARY KEY (id);


--
-- Name: doc_chunks doc_chunks_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.doc_chunks
    ADD CONSTRAINT doc_chunks_pkey PRIMARY KEY (id);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: bench_hnsw; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX bench_hnsw ON public.bench USING hnsw (embedding public.vector_cosine_ops);


--
-- Name: doc_chunks doc_chunks_document_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.doc_chunks
    ADD CONSTRAINT doc_chunks_document_id_fkey FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;


--
-- Name: documents documents_owner_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_owner_id_fkey FOREIGN KEY (owner_id) REFERENCES public.users(id);


--
-- PostgreSQL database dump complete
--

\unrestrict KYM5lKBoIZZloln7ex0mh3AofLOQahUD7DxKPdNe3mvlheNpZfiPklWJRUpdHPR

--
-- PostgreSQL database dump
--

\restrict bN7zSAreGAZ9tOjaUk16GNv132Am3DYwRCMWi867AYtiGjdvdC5LLQGf2Y3wKAG

-- Dumped from database version 16.16 (Debian 16.16-1.pgdg12+1)
-- Dumped by pg_dump version 16.16 (Debian 16.16-1.pgdg12+1)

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
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: app
--

COPY public.users (id, email, name, role) FROM stdin;
b64f9b9c-71bd-47d9-b599-d3b1c9f9172a	naveen@example.com	Naveen	member
6d91e172-c95d-42c4-9f28-518b663fc200	hima@example.com	Hima	member
eefae106-114c-417e-be9c-c865bcb1cedd	admin@example.com	Admin	admin
\.


--
-- PostgreSQL database dump complete
--

\unrestrict bN7zSAreGAZ9tOjaUk16GNv132Am3DYwRCMWi867AYtiGjdvdC5LLQGf2Y3wKAG

