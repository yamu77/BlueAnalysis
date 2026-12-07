import os
import re
import time
import urllib.parse
from io import StringIO

import pandas as pd
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright
from tqdm import tqdm

SWITCH_STUDENTS = {"ホシノ（臨戦）", "シュン（水着）"}


def get_student_list() -> pd.DataFrame:
    url = "https://bluearchive.wikiru.jp/?%E3%82%AD%E3%83%A3%E3%83%A9%E3%82%AF%E3%82%BF%E3%83%BC%E4%B8%80%E8%A6%A7"
    response = requests.get(url)
    response.encoding = "utf-8"

    # テーブルの読み込み
    df = pd.read_html(StringIO(response.text), attrs={"id": "sortabletable1"})[0]
    df = df.dropna(subset=["名前"])
    df.columns = df.columns.str.replace(" ", "")
    df = df.apply(lambda x: x.str.replace(" ", "") if x.dtype == "object" else x)
    df = df.drop(["__画像__", "募集", "追加"], axis=1)

    return df


def get_student_appearance() -> pd.DataFrame:
    url = "https://bluearchive.wikiru.jp/?%E3%82%AD%E3%83%A3%E3%83%A9%E3%82%AF%E3%82%BF%E3%83%BC%E5%AE%9F%E8%A3%85%E5%B1%A5%E6%AD%B4"

    response = requests.get(url)
    response.encoding = "utf-8"

    # テーブルの読み込み
    df = pd.read_html(StringIO(response.text), attrs={"id": "sortabletable1"})[0]
    df = df.dropna(subset=["名前"])
    df.columns = df.columns.str.replace(" ", "")
    drop_columns = [i for i in df.columns if i not in ["名前", "実装日"]]
    df = df.drop(drop_columns, axis=1)

    return df


def get_student_profile_for_playwright(url, switch=False) -> dict:
    """キャラクターのプロフィール情報を取得する関数

    Args:
        url (str): キャラクターページのURL

    Returns:
        dict: キャラクターのプロフィール情報
    """
    with sync_playwright() as p:
        # 環境変数 PLAYWRIGHT_PROXY があれば、そのプロキシ経由で接続する
        proxy_server = os.environ.get("PLAYWRIGHT_PROXY")
        if proxy_server:
            browser = p.chromium.launch(proxy={"server": proxy_server})
        else:
            browser = p.chromium.launch()
        page = browser.new_page()

        page.goto(url)

        # 指定要素は切り替えの有無で変える
        if switch:
            profile = {
                "名前": page.locator(
                    "#content_1_0+p+div>div:nth-child(3) table > tbody > tr:nth-child(2) > td:nth-child(3)"
                ).text_content(),
                "学園": page.locator(
                    "#content_1_0+p+div >div:nth-child(3) table > tbody > tr:nth-child(12) > td:nth-child(2)"
                ).text_content(),
                "部活": page.locator(
                    "#content_1_0+p+div >div:nth-child(3) table > tbody > tr:nth-child(13) > td:nth-child(2)"
                ).text_content(),
                "年齢": page.locator(
                    "#content_1_0+p+div >div:nth-child(3) table > tbody > tr:nth-child(14) > td:nth-child(2)"
                ).text_content(),
                "誕生日": page.locator(
                    "#content_1_0+p+div >div:nth-child(3) table > tbody > tr:nth-child(15) > td:nth-child(2)"
                ).text_content(),
                "身長": page.locator(
                    "#content_1_0+p+div >div:nth-child(3) table > tbody > tr:nth-child(16) > td:nth-child(2)"
                ).text_content(),
            }
            table = page.locator(
                "#content_1_0+p+div>div:nth-child(3)>div:nth-child(3)"
            ).inner_html()
        else:
            profile = {
                "名前": page.locator(
                    "#content_1_0+p+div>div:nth-child(2) table > tbody > tr:nth-child(2) > td:nth-child(3)"
                ).text_content(),
                "学園": page.locator(
                    "#content_1_0+p+div >div:nth-child(2) table > tbody > tr:nth-child(12) > td:nth-child(2)"
                ).text_content(),
                "部活": page.locator(
                    "#content_1_0+p+div >div:nth-child(2) table > tbody > tr:nth-child(13) > td:nth-child(2)"
                ).text_content(),
                "年齢": page.locator(
                    "#content_1_0+p+div >div:nth-child(2) table > tbody > tr:nth-child(14) > td:nth-child(2)"
                ).text_content(),
                "誕生日": page.locator(
                    "#content_1_0+p+div >div:nth-child(2) table > tbody > tr:nth-child(15) > td:nth-child(2)"
                ).text_content(),
                "身長": page.locator(
                    "#content_1_0+p+div >div:nth-child(2) table > tbody > tr:nth-child(16) > td:nth-child(2)"
                ).text_content(),
            }
            table = page.locator(
                "#content_1_0+p+div>div:nth-child(2)>div:nth-child(2)"
            ).inner_html()
        browser.close()

        return profile, table


def convert_grade(grade: str, age: str) -> str:
    num_match = re.search(r"(\d+)", grade)

    if num_match:
        return f"{num_match.group(1)}年"
    else:
        age_numeric = age.replace("歳", "")
        if not age_numeric.isdecimal():
            return "不明"
        elif int(age_numeric) >= 18:
            return "3年(推定)"
        elif int(age_numeric) >= 17:
            return "2年(推定)"
        elif int(age_numeric) <= 16:
            return "1年(推定)"
        else:
            return grade


def get_student_profile(name: str, switch=False) -> pd.DataFrame:
    # URLを指定
    url = f"https://bluearchive.wikiru.jp/?{name}"

    response = requests.get(url)
    response.encoding = "utf-8"

    soup = BeautifulSoup(response.text, "html.parser")
    # urlパラメータの取得
    parm = url.split("?")[1]
    param_parsed = urllib.parse.unquote(parm)
    # 切り替え可能な生徒の場合はplaywrightでスクレイピング
    if param_parsed in SWITCH_STUDENTS:
        profile, table = get_student_profile_for_playwright(url, switch)
    else:
        profile = {
            "名前": soup.select_one(
                "#content_1_0+div>table > tbody > tr:nth-child(2) > td:nth-child(3)"
            ).text.strip(),
            "学園": soup.select_one(
                "#content_1_0+div>table > tbody > tr:nth-child(12) > td"
            ).text.strip(),
            "部活": soup.select_one(
                "#content_1_0+div>table > tbody > tr:nth-child(13) > td"
            ).text.strip(),
            "年齢": soup.select_one(
                "#content_1_0+div>table > tbody > tr:nth-child(14) > td"
            ).text.strip(),
            "誕生日": soup.select_one(
                "#content_1_0+div>table > tbody > tr:nth-child(15) > td"
            ).text.strip(),
            "身長": soup.select_one(
                "#content_1_0+div>table > tbody > tr:nth-child(16) > td"
            ).text.strip(),
        }
        table = soup.select_one("#content_1_0+div+div>table")
    df_profile = pd.DataFrame(data=[profile], columns=profile.keys())

    # ゲーム上のステータス取得
    df_status = pd.read_html(StringIO(str(table)))[0]
    df_status = df_status.head(5)

    # データフレームの整形
    columns = []
    values = []
    for i in range(0, len(df_status), 2):
        columns.extend(list(df_status.iloc[:, i].values))
        values.extend(list(df_status.iloc[:, i + 1].values))

    df_status = pd.DataFrame(data=[values], columns=columns)
    # 欠損値を0埋め
    df_status = df_status.fillna(0)
    # 並び替え
    sorted_columns = [
        "HP",
        "攻撃力",
        "治癒力",
        "命中値",
        "会心値",
        "安定値",
        "CC強化力",
        "会心ダメージ",
        "射程距離",
        "CC抵抗力",
        "防御力",
        "回避値",
        "防御貫通値",
        "コスト回復力",
    ]
    df_status = df_status[sorted_columns]

    # HP、攻撃力、治癒力のステータスは★5Lv90のみ記録
    value_HP = df_status.iloc[0, 0].split("/")
    df_status.iloc[0, 0] = f"{value_HP[-1]}"

    value_ATK = df_status.iloc[0, 1].split("/")
    df_status.iloc[0, 1] = f"{value_ATK[-1]}"

    value_RCV = df_status.iloc[0, 2].split("/")
    df_status.iloc[0, 2] = f"{value_RCV[-1]}"

    df = pd.concat([df_profile, df_status], axis=1)

    return df


# 生徒一覧の取得
df_student_list = get_student_list()
# 生徒実装日の取得
df_student_appearance = get_student_appearance()
df = pd.merge(df_student_list, df_student_appearance, on="名前", how="left")
# 生徒名のリストを取得
student_list = list(df["名前"].values)
df_student_profile = pd.DataFrame()
# 切り替え生徒用スイッチ
SWITCH_STUDENT = False
for student in tqdm(student_list):
    # Wiki側の一時的な応答不良（ブロックページ等）で全行程が止まらないよう、
    # 1人あたり最大5回まで間隔を空けて再試行する
    df_one = None
    last_error = None
    for attempt in range(5):
        try:
            df_one = get_student_profile(student, SWITCH_STUDENT)
            break
        except Exception as e:
            last_error = e
            time.sleep(10 * (attempt + 1))
    if df_one is None:
        raise RuntimeError(f"Error from {student}: {last_error}") from last_error
    df_student_profile = pd.concat([df_student_profile, df_one], axis=0)
    # 切り替え生徒の場合切り替える
    if student in SWITCH_STUDENTS:
        SWITCH_STUDENT = not SWITCH_STUDENT
    time.sleep(1)
df_student_profile.to_csv(
    "public/students_profile_raw.csv", index=False, encoding="utf-8"
)
# インデックスのリセット
df_student_profile.reset_index(drop=True, inplace=True)
df.reset_index(drop=True, inplace=True)
# 重複カラム削除
df_student_profile.drop(columns=["名前", "射程距離"], inplace=True)
# 誕生日の書式をMM月DD日からMM/DDに変更
df_student_profile["誕生日"] = (
    df_student_profile["誕生日"].str.replace("月", "/").str.replace("日", "")
)
# カラム名の変更
df_student_profile.rename(columns={"学園": "学年"}, inplace=True)
# 学年の整形
df_student_profile["学年"] = df_student_profile.apply(
    lambda row: convert_grade(row["学年"], row["年齢"]),
    axis=1,
)
df = pd.concat([df, df_student_profile], axis=1)
df.rename(columns={"攻撃": "攻撃属性"}, inplace=True)
df.rename(columns={"防御": "防御属性"}, inplace=True)
# 名前でソート
df = df.sort_values("名前")

# 射程距離は整数として出力（to_json で 1000.0 にならないようにする）
df["射程距離"] = pd.to_numeric(df["射程距離"], errors="coerce").astype("int64")

# CSVファイルとして保存
df.to_csv("public/students.csv", index=False, encoding="utf-8")

# JSONファイルとして保存
df.to_json("public/students.json", orient="records", force_ascii=False, indent=4)
