"""Read-only Streamlit Community Cloud entrypoint."""
from pathlib import Path
import importlib.util
import tempfile
import streamlit as st
import snapshot

@st.cache_data(ttl=300,show_spinner=False)
def active_revision():
    return snapshot.revision(st.secrets['SUPABASE_READER_DSN'])

@st.cache_resource(max_entries=2,show_spinner='Memuat data pasar…')
def download(version):
    folder=tempfile.TemporaryDirectory(prefix='nusa-')
    actual=snapshot.restore(st.secrets['SUPABASE_READER_DSN'],folder.name)
    if actual!=version:
        active_revision.clear()
        raise RuntimeError('Version changed')
    return folder

def main():
    try:
        rev=active_revision()
        if not rev:
            st.info('Data pertama belum tersedia. Jalankan workflow NusaSentiment Daily di GitHub Actions.')
            return
        folder=download(rev)
        st.session_state.last_cloud=(rev,folder)
    except Exception:
        if 'last_cloud' not in st.session_state:
            st.error('Data pasar belum dapat dimuat. Periksa koneksi Supabase, izin pembaca, dan konfigurasi Secrets.')
            return
        rev,folder=st.session_state.last_cloud
        st.warning('Supabase belum dapat dijangkau. Menampilkan salinan terakhir sesi ini.')

    @st.fragment(run_every='5m')
    def check():
        try:
            updated=active_revision()
        except Exception:
            st.caption('Pemeriksaan pembaruan tertunda.')
            return
        if updated and updated!=rev:
            st.rerun()
    check()
    script=Path(__file__).with_name('app.py')
    # Isolate Streamlit sessions without runpy mutating the shared module registry.
    spec=importlib.util.spec_from_file_location('nusa_dashboard',script)
    dashboard=importlib.util.module_from_spec(spec)
    dashboard.CLOUD_ROOT=Path(folder.name)
    spec.loader.exec_module(dashboard)

if __name__=='__main__':
    main()
