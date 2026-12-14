"""
해당 코드가 만드는 파일
1) raw_steamspy.csv  : SteamSpy 게임 목록 (appid, name, developer, owners, price, positive/negative 등) , SteamSpy에서 받아온 게임 목록 원본을 그대로 저장해 두는 1차 체크포인트입니다
2) modified_steam_data.csv : 목록 앞쪽 MAX_GAMES(2,000)개에 리뷰 등급과 Steam 상점 정보를 붙인 파일(분석 노트북의 입력 데이터)
                              

수집 방법
-1단계: SteamSpy API(request=all)로 게임 목록을 받는다. MAX_GAMES개가 모일 때까지 필요한 페이지만 받는다.
-2단계: 중복 appid를 제거한 목록의 앞쪽 MAX_GAMES개에 대해
    (a) 리뷰 등급/리뷰 수: Steam 리뷰 API(appreviews). 응답이 상점 안내 페이지("Welcome to Steam")로
        리다이렉트되면 SteamSpy의 긍정/부정 수로 대체하고, 등급은 infer_steam_rating() 규칙으로 계산한다.
    (b) 리뷰 200개 이상 & 부정 등급이 아닌 게임에만 Steam 상점 API(appdetails)로 장르, 카테고리,
        지원 언어, OS, 출시일 등을 받는다. 조건을 통과하면 keep=True, 아니면 keep=False로 기록한다.

참고
  - API 요청 제한 때문에 요청 사이에 대기 시간을 둔다. 수집에는 수십 분~수 시간이 걸릴 수 있다.
  - 중간에 멈춰도 같은 명령으로 다시 실행하면 raw_steam_enriched.csv의 진행분부터 이어서 수집한다.
  - SteamSpy/Steam 데이터는 계속 변하므로 실행 시점에 따라 결과가 조금 달라질 수 있다.
    같은 데이터로 분석을 재현하려면 함께 제출한 두 CSV 파일을 그대로 사용하면 된다.
"""
import os
import time
import requests
import pandas as pd
import re

MAX_GAMES = 2000 #수집하려는 최대 게임의 수 

HEADERS = {
    #유저 에이전트 
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),#서버 응답을 JSON 형식으로 받기 위한 설정
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

SESSION = requests.Session()#기존 연결을 재사용하도록 설정
SESSION.headers.update(HEADERS)
SESSION.cookies.update({#특정 게임은 연령을 제한하는경우가 있기에 필터링우회
    "birthtime": "568022401",
    "lastagecheckage": "1-0-1990",
    "wants_mature_content": "1",
})

#스팀 공식 게임평가 기준을 근사하게 구현한 함수
#만일 한국에서 접근 불가한 게임 페이지인 경우 steamSpy의 긍정/부정리뷰수를 이용하여
#근사하게 추정하는 함수 
def infer_steam_rating(pos, neg):
    tot = pos + neg
    if tot < 10:
        return f"{tot} user reviews"
    ratio = pos / tot
    if ratio >= 0.95 and tot >= 500:
        return "Overwhelmingly Positive"
    elif ratio >= 0.80 and tot >= 50:
        return "Very Positive"
    elif ratio >= 0.80:
        return "Positive"
    elif ratio >= 0.70:
        return "Mostly Positive"
    elif ratio >= 0.40:
        return "Mixed"
    return "Negative"


#짧은 시간에 많은 요청을 보내 서버에서 차단(ERROR:429)할 경우 60초 대기 후 재시도하는 함수
#일시적인 네트워크 오류나 시간 초과가 발생해도 5초 간격으로 최대 5번까지 다시 요청함
def get_with_retry(url, tries=5, timeout=15, wait=60):
    last_err = None
    for _ in range(tries):
        try:
            r = SESSION.get(url, timeout=timeout)
            if r.status_code == 429:
                print(f"  429 Rate Limit -> {wait}초 대기 후 재시도")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            last_err = e
            time.sleep(5)
    raise RuntimeError(f"요청 실패: {url} ({last_err})")

#API 응답을 json으로 변환하는 함수
#한국에서 접근 불가능한 게임인경우 접근 불가를 감지하여 steamSpy의 데이터로 대체하기 위한 함수
def fetch_json(url, timeout=15):
    r = get_with_retry(url, timeout=timeout)
    try:
        return r.json()
    except ValueError:
        title_match = re.search(r"<title>(.*?)</title>", r.text, re.IGNORECASE | re.DOTALL)
        page_title = title_match.group(1).strip() if title_match else r.text[:100]
        raise RuntimeError(f"JSON 아님 status={r.status_code} | title={page_title!r}")


#1단계: SteamSpy 목록 수집-------------------------------------------------------------------------------------------------------

#SteamSpy API에서 지정한 페이지의 게임 목록(대략 1,000개)을 받아오는 함수
#서버 부하로 응답이 중간에 잘리는 경우(990개 미만,1000개가 정상이므로) 90초 대기 후 최대 5회까지 재시도함
def fetch_steamspy_page(page):
    url = f"https://steamspy.com/api.php?request=all&page={page}"
    data = None
    for attempt in range(1, 6):
        res = requests.get(url, headers=HEADERS, timeout=90)
        try:
            data = res.json()
        except ValueError:
            data = None
        if isinstance(data, dict) and len(data) >= 990:
            return data
        print(f"[1단계] Page {page} 비정상 응답 (시도 {attempt}/5) status={res.status_code}, "
              f"개수={len(data) if isinstance(data, dict) else 0}, 응답 앞부분={res.text[:100]!r}")
        time.sleep(90)
    raise RuntimeError(f"Page {page} 수집 실패. 몇 분~몇 시간 뒤 다시 실행하세요.")


#MAX_GAMES가 설정되어 있으면 그 개수만큼, 미설정(None/0)이면 기본 5,000개(5페이지)까지 수집
#페이지당 약 1,000개씩 받아오며, 목표 개수(2,000개)가 채워지면 나머지 페이지는 받지 않고 중단 후 저장
def fetch_steamspy_list(raw_spy_path="raw_steamspy.csv"):
    if os.path.exists(raw_spy_path):
        print(f"[1단계] 기존 파일({raw_spy_path})을 불러옵니다.")
        return pd.read_csv(raw_spy_path)

    need = MAX_GAMES or 5000
    all_games = []
    for page in range(5):
        all_games.extend(fetch_steamspy_page(page).values())
        unique = len({g["appid"] for g in all_games})
        print(f"[1단계] Page {page} 수집 완료 (누적 {len(all_games)}개, 중복 제거 후 {unique}개)")
        if unique >= need:
            break
        time.sleep(62)

    df_spy = pd.DataFrame(all_games)
    df_spy.to_csv(raw_spy_path, index=False, encoding="utf-8-sig")
    print(f"[1단계] 저장 완료: {raw_spy_path} ({len(df_spy)}행)")
    return df_spy


#2단계: 리뷰 필터링 + 상점 상세 피처 수집-----------------------------------------------------------------------------------------

#1단계(SteamSpy 목록) 데이터를 바탕으로 스팀 리뷰 등급과 상점 상세 정보를 결합해 최종 CSV를 만드는 함수
#  -기존 enriched 파일이 있으면 이미 처리된 게임은 건너뛰고 이어서 수집 (100개마다 중간 저장)
#  -지역 제한 등으로 스팀 리뷰 API가 상점 메인("Welcome to Steam")으로 리다이렉트될 경우,
#1단계에서 받아둔 SteamSpy의 긍정/부정 리뷰 수와 infer_steam_rating()으로 등급을 대체 계산
#  -리뷰 200개 이상, 부정 등급 제외, 정식 게임(type=="game") 조건을 만족하는 행만 keep=True로 표시
def enrich_and_filter_games(df_spy, checkpoint_path="modified_steam_data.csv"):
    valid_ratings = {
        "Mixed",
        "Mostly Positive",
        "Positive",
        "Very Positive",
        "Overwhelmingly Positive",
    }

    processed = {}
    if os.path.exists(checkpoint_path) and os.path.getsize(checkpoint_path) > 10:
        try:
            df_ckpt = pd.read_csv(checkpoint_path)
            processed = {int(r["appid"]): r.to_dict() for _, r in df_ckpt.iterrows()}
            print(f"[2단계] 기존 진행분 {len(processed)}개 확인. 이어서 수집합니다.")
        except pd.errors.EmptyDataError:
            print("[2단계] 체크포인트가 비어 있어 처음부터 시작합니다.")
    #100개 처리될 때마다, 또는 연속 오류 10회로 중단되기 직전에 중간 백업(체크포인트)을 저장하는 함수
    def save_ckpt():
        if processed:
            pd.DataFrame(list(processed.values())).to_csv(
                checkpoint_path, index=False, encoding="utf-8-sig"
            )

    total_count = len(df_spy)
    new_cnt = 0
    consec_fail = 0   # 연속 실패 횟수 (IP 제한 시 계속 두드리지 않기 위한 안전장치)

    for _, row in df_spy.iterrows():
        appid = int(row["appid"])
        if appid in processed:
            continue

        record = {
            "appid": appid,
            "name": row.get("name"),
            "developer": row.get("developer", ""),
            "owners_raw": row.get("owners", ""),
            "average_forever": row.get("average_forever", 0),
            "price_raw": row.get("price", 0),
            "initialprice_raw": row.get("initialprice", 0),
            "keep": False,
        }

        try:
            # 2-1. 리뷰 등급, 리뷰 수, 긍정/부정 수 (지역 제한 시 SteamSpy 데이터로 대체)
            rev_url = (
                f"https://store.steampowered.com/appreviews/{appid}"
                "?json=1&language=all&purchase_type=all&cc=us"
            )
            try:
                summary = fetch_json(rev_url, timeout=10).get("query_summary", {})
                rating_desc = summary.get("review_score_desc", "")
                total_reviews = summary.get("total_reviews", 0)
                total_pos = summary.get("total_positive", 0)
                total_neg = summary.get("total_negative", 0)
            except RuntimeError as re_err:
                if "Welcome to Steam" in str(re_err):
                    total_pos = int(row.get("positive", 0))
                    total_neg = int(row.get("negative", 0))
                    total_reviews = total_pos + total_neg
                    rating_desc = infer_steam_rating(total_pos, total_neg)
                    print(f"[대체] appid {appid} 상점 리다이렉트 -> SteamSpy 리뷰 수({total_reviews}개) 적용")
                else:
                    raise

            record.update({
                "review_score_desc": rating_desc,
                "total_reviews": total_reviews,
                "total_positive": total_pos,
                "total_negative": total_neg,
            })

            #조건 미달이면 상세 API는 호출하지 않음
            if total_reviews >= 200 and rating_desc in valid_ratings:
                time.sleep(1.0)
                # 2-2. 상점 상세 정보
                det_url = (
                    f"https://store.steampowered.com/api/appdetails"
                    f"?appids={appid}&cc=us&l=english"
                )
                det_json = fetch_json(det_url, timeout=10).get(str(appid), {})

                # 게임(type == "game")만 유지 (DLC/소프트웨어/데모 제외)
                if det_json.get("success") and det_json["data"].get("type") == "game":
                    d = det_json["data"]
                    genres_list = [g["description"] for g in d.get("genres", [])]
                    categories_list = [c["description"] for c in d.get("categories", [])]

                    raw_langs = d.get("supported_languages", "")
                    clean_langs = raw_langs.split("<br>")[0] if raw_langs else ""
                    lang_count = len([l for l in clean_langs.split(",") if l.strip()])

                    platforms = d.get("platforms", {})
                    os_list = [
                        name for name, ok in [
                            ("Windows", platforms.get("windows", False)),
                            ("Mac", platforms.get("mac", False)),
                            ("Linux", platforms.get("linux", False)),
                        ] if ok
                    ]

                    record.update({
                        "keep": True,
                        "is_free": int(bool(d.get("is_free", False))),
                        "genres": ",".join(genres_list),
                        "categories": ",".join(categories_list),
                        "language_count": lang_count,
                        "os": ",".join(os_list),
                        "release_date": d.get("release_date", {}).get("date", ""),
                        "is_indie": int("Indie" in genres_list),
                    })

            #탈락/통과 상관없이 여기서 한 번만 기록
            processed[appid] = record
            new_cnt += 1
            consec_fail = 0

        except Exception as e:
            #기록하지 않음 -> 다음 실행 때 이 appid를 다시 시도
            consec_fail += 1
            print(f"[오류] appid {appid}: {e}")
            if consec_fail >= 10:
                save_ckpt()
                raise SystemExit(
                    "\n연속 10회 실패 -> Steam이 요청을 제한 중일 가능성이 큽니다.\n"
                    "지금까지의 진행분은 저장했습니다. 30분~1시간 뒤 다시 실행하세요."
                )
            time.sleep(10)

        if new_cnt > 0 and new_cnt % 100 == 0:
            save_ckpt()
            kept = sum(1 for v in processed.values() if v.get("keep") is True)
            print(f"[2단계] 진행: {len(processed)}/{total_count} (유효 데이터 누적: {kept}개)")

        time.sleep(1.5)

    save_ckpt()
    return pd.DataFrame(list(processed.values()))


if __name__ == "__main__":
    df_spy = fetch_steamspy_list()
    df_target = df_spy.drop_duplicates(subset=["appid"])
    if MAX_GAMES:
        df_target = df_target.head(MAX_GAMES)
    df_target = df_target.reset_index(drop=True)
    df_enriched = enrich_and_filter_games(df_target)
    kept = int((df_enriched["keep"] == True).sum())
    print(f"\n[완료] modified_steam_data.csv: {len(df_enriched)}행 (분석 대상 keep=True: {kept}행)")
