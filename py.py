import math
import pandas as pd
import plotly.express as px
import serpapi
import streamlit as st

# GUI
st.set_page_config(page_title="eBay Scraper", layout="wide", page_icon="📊")
st.title("📊 eBay Scraper")
st.markdown("Search for products and get insights.")

with st.sidebar:
    st.header("⚙️ Config")
    api_key = st.text_input("🔑 SerpAPI Key", type="password")

    st.divider()

    st.header("🔍 Search Parameters")
    search_query = st.text_input("Query")
    num_results = st.selectbox("Number of results", options=[60, 120, 240], index=0)

    colA, colB = st.columns(2)

    with colA:
        min_p = st.number_input("Min Price ($)", min_value=1, value=1, step=100)

    with colB:
        max_p = st.number_input("Max Price ($)", min_value=0, value=0, step=100)

    condition_filter = st.selectbox("Condition", ["Any", "New", "Used", "Refurbished"])

    st.divider()

    search_button = st.button("🚀 Run", use_container_width=True, type="primary")


# Extraction
def fetch_serpapi_data(query, api_key, num_results, min_p, max_p, condition_filter):
    client = serpapi.Client(api_key=api_key)
    params = {
        "engine": "ebay",
        "_nkw": query,
        "ebay_domain": "ebay.com",
        "_ipg": str(num_results),
        "_udlo": "1",
    }
    # Price
    if min_p > 1:
        params["_udlo"] = str(min_p)
    if max_p > 0 and max_p > min_p:
        params["_udhi"] = str(max_p)

    # Condition (Using eBay's official numeric IDs https://developer.ebay.com/api-docs/sell/static/metadata/condition-id-values.html)
    if condition_filter == "New":
        params["LH_ItemCondition"] = "1000|1500|1750"
    elif condition_filter == "Used":
        params["LH_ItemCondition"] = "2750|2990|3000|3010|4000|5000|6000|7000"
    elif condition_filter == "Refurbished":
        params["LH_ItemCondition"] = "2000|2010|2020|2030|2500"

    results = client.search(params)
    organic_results = results.get("organic_results")

    extracted_data = []

    for result in organic_results:
        title = result.get("title")
        condition = result.get("condition")
        link = result.get("link")
        price = result.get("price").get("extracted", 0)
        if price == 0:
            continue
        shipping = result.get("shipping")
        if isinstance(shipping, dict):
            shipping = result.get("shipping").get("extracted")
        else:
            shipping = 0
        percent = result.get("seller").get("positive_feedback_in_percentage", 0)
        sales = result.get("seller").get("reviews", 0)

        trust_score = percent * (1 - (1 / math.sqrt(sales + 1)))

        extracted_data.append(
            {
                "Title": title,
                "Price": price,
                "Shipping": shipping,
                "Trust Score": round(trust_score, 2),
                "Condition": condition,
                "Link": link,
            }
        )

    df = pd.DataFrame(extracted_data)
    csv_filename = "latest_data.csv"
    df.to_csv(csv_filename, index=False)
    return df, csv_filename


# AppMng
if search_button:
    if not api_key:
        st.sidebar.error("⚠️ Please enter your SerpAPI Key first.")
    else:
        with st.spinner("اتقل تاخد حاجة نضيفة"):
            df, csv_file = fetch_serpapi_data(
                search_query, api_key, num_results, min_p, max_p, condition_filter
            )
            st.success(f"Successfully scraped {len(df)} items and saved to {csv_file}!")

            with st.expander("View Raw Extracted Data (CSV Format)"):
                st.dataframe(df, use_container_width=True)

            st.divider()
            st.header("Visual Analytics")
            col1, col2 = st.columns(2)

            with col1:
                st.subheader("3D Market")
                st.caption("Price vs. Shipping vs. Seller Trust")

                fig_3d = px.scatter_3d(
                    df,
                    x="Price",
                    y="Shipping",
                    z="Trust Score",
                    color="Condition",
                    hover_name="Title",
                    opacity=0.7,
                    template="plotly_dark",
                )

                centroid_x = df["Price"].mean()
                centroid_y = df["Shipping"].mean()
                centroid_z = df["Trust Score"].mean()

                fig_3d.add_scatter3d(
                    x=[centroid_x],
                    y=[centroid_y],
                    z=[centroid_z],
                    mode="markers+text",
                    marker=dict(size=12, color="black", symbol="square"),
                    textposition="top center",
                    name="Centroid",
                )

                fig_3d.update_layout(margin=dict(l=0, r=0, b=0, t=0))
                st.plotly_chart(fig_3d, use_container_width=True)

            with col2:
                st.subheader("Pricing Tactics Heatmap")
                st.caption(
                    "+ve means they move together while -ve mean they are opposite"
                )
                numeric_df = df[["Price", "Shipping", "Trust Score"]]
                corr_matrix = numeric_df.corr()
                fig_heat = px.imshow(
                    corr_matrix,
                    text_auto=True,
                    color_continuous_scale="RdBu_r",
                    aspect="auto",
                )
                st.plotly_chart(fig_heat, use_container_width=True)
