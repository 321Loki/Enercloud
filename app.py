"""EnerCloud: login page + dashboard.   Run with:  streamlit run app.py"""
import matplotlib.pyplot as plt
import streamlit as st

import auth
import simulator as sim

st.set_page_config(page_title="EnerCloud", page_icon=":material/bolt:", layout="wide")
auth.ensure_demo_user()
st.session_state.setdefault("user", None)


def login_page():
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.title("EnerCloud")
        st.caption("Energy-efficient VM placement for green cloud computing")
        tab_in, tab_up = st.tabs(["Login", "Sign up"])

        with tab_in:
            with st.form("login"):
                user = st.text_input("Username")
                pwd = st.text_input("Password", type="password")
                if st.form_submit_button("Login", width="stretch"):
                    if auth.verify(user, pwd):
                        st.session_state.user = user.strip().lower()
                        st.rerun()
                    st.error("Wrong username or password.")
            

        with tab_up:
            with st.form("signup"):
                new_user = st.text_input("Choose a username")
                new_pwd = st.text_input("Choose a password", type="password")
                confirm = st.text_input("Confirm password", type="password")
                if st.form_submit_button("Create account", width="stretch"):
                    if new_pwd != confirm:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg = auth.register(new_user, new_pwd)
                        (st.success if ok else st.error)(msg)


@st.cache_data
def run(n_servers, peak_vms, seed):
    return sim.run_simulation(n_servers, peak_vms, seed)


def dashboard():
    with st.sidebar:
        st.subheader(f"Hello, {st.session_state.user}")
        if st.button("Logout", width="stretch"):
            st.session_state.user = None
            st.rerun()
        st.divider()
        st.markdown("**Data center settings**")
        n_servers = st.slider("Physical servers", 5, 40, 20)
        peak_vms = st.slider("Peak VM requests per hour", 10, 150, 60)
        seed = st.number_input("Random seed", 0, 9999, 42)

    df = run(n_servers, peak_vms, int(seed))
    s = sim.summarize(df)

    st.title("EnerCloud dashboard")
    st.caption("Existing system (First Fit, all servers on) vs EnerCloud (power-aware placement + sleep) over 24 hours")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Existing energy", f"{s['energy_old']:.1f} kWh")
    c2.metric("EnerCloud energy", f"{s['energy_new']:.1f} kWh", f"-{s['energy_old'] - s['energy_new']:.1f} kWh", delta_color="inverse")
    c3.metric("Energy saved", f"{s['saving_pct']:.1f} %")
    c4.metric("Avg active servers", f"{s['active_new']:.1f}", f"{s['active_new'] - s['active_old']:.1f} vs existing", delta_color="inverse")

    left, right = st.columns(2)
    with left:
        st.subheader("Power draw per hour (W)")
        st.line_chart(df.set_index("Hour")[["Existing power (W)", "EnerCloud power (W)"]])
    with right:
        st.subheader("Active servers per hour")
        st.line_chart(df.set_index("Hour")[["Existing active servers", "EnerCloud active servers"]])

    left, right = st.columns(2)
    with left:
        st.subheader("Server utilization (%)")
        st.line_chart(df.set_index("Hour")[["Existing utilization (%)", "EnerCloud utilization (%)"]])
    with right:
        st.subheader("Total energy and performance")
        fig, ax = plt.subplots(figsize=(5, 3.2))
        bars = ax.bar(["Existing", "EnerCloud"], [s["energy_old"], s["energy_new"]], color=["#9aa0a6", "#1D9E75"])
        ax.bar_label(bars, fmt="%.1f kWh")
        ax.set_ylabel("Energy (kWh)")
        ax.spines[["top", "right"]].set_visible(False)
        st.pyplot(fig)
        st.caption(
            f"Rejected VM requests: existing {s['rejected_old']}, EnerCloud {s['rejected_new']} "
            f"| Avg utilization: {s['util_old']:.0f}% vs {s['util_new']:.0f}%"
        )

    with st.expander("Hourly results table"):
        st.dataframe(df, width="stretch", hide_index=True)
    st.download_button("Download results (CSV)", df.to_csv(index=False), "enercloud_results.csv", "text/csv")


if st.session_state.user:
    dashboard()
else:
    login_page()
