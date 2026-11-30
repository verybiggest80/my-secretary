"""每月手動設定檔(months/YYYY-MM.py)會用到的小工具。

病房CR「明日會議提醒」的複製範本都在這裡,逐字照使用者給的格式(空白、冒號都要一樣,不要「修正」)。
晨會Seminar 不用寫進提醒:首頁會依會議表自動產生(<晨會Seminar (附餐)> 格式)。
"""
import datetime

_YM = [None, None]


def set_month(y, m):
    _YM[0], _YM[1] = y, m


def dl(d):
    """日期標籤,例:12/1(二)"""
    y, m = _YM
    return f"{m}/{d}({'一二三四五六日'[datetime.date(y, m, d).weekday()]})"


def mt(time, title, speaker='', host='', place=''):
    """會議表的一筆(首頁「明日會議提醒」顯示用)"""
    return dict(time=time, title=title, speaker=speaker, host=host, place=place)


# ---------- 病房CR 提醒範本 ----------
def cr_teaching(time='07:45~08:30'):
    return {"label": "CR teaching", "text": f"提醒:\n明日晨會: CR teaching \n時間: {time}\n地點: 3樓會議室"}


def orientation(d, speaker):
    return {"label": "腎臟科Orientation",
            "text": f"提醒:  \n{dl(d)}晨會: \n時間: 07:45~08:30  \n主題: 腎臟科Orientation\n地點: 三樓會議室\n主講者: {speaker}"}


def big_med(d, place, speaker):
    """大內科晨會(所有內科晨會都提醒,不論地點)"""
    return {"label": "大內科晨會",
            "text": f"提醒:  \n{dl(d)}大內科晨會: \n時間: 07:30~08:30  \n主題: 大內科晨會\n地點: {place} \n主講者:{speaker}"}


def teaching_opd(d, vs, members, time='AM 08:30'):
    """教學門診;members 只寫名字,不寫電話,例:「周裕軒、黃詠恩」"""
    return {"label": "教學門診",
            "text": f"提醒: \n{dl(d)}{vs}教學門診:\n時間: {time}\n地點: 教學門診區\n參加人員: {members}"}


def dept_meeting(d, time='07:30~08:30'):
    """科務會議(沒有主講者那行)"""
    return {"label": "科務會議",
            "text": f"提醒: \n{dl(d)}晨會:\n時間: {time} \n主題: 科務會議\n地點: 3樓會議室"}


def journal(d, label, topic, speaker, host, time='07:30~08:30'):
    """Journal reading / Morbidity and Mortality / Case conference,以及其他 3F 晨會(南區病理討論會預報、資料庫會議…)
    主講者/主持人不要加 (主講)/(主持) 註記"""
    return {"label": label,
            "text": f"提醒: \n{dl(d)}晨會:\n時間: {time} \n主題: {topic}\n地點: 3樓會議室\n主講者/主持人: {speaker}、{host}"}


def long_stay(d, speaker, time='11:30~12:30'):
    """超長期、14天再入院暨住院醫師座談會(附午餐)"""
    return {"label": "超長期暨座談會",
            "text": f"提醒:  \n{dl(d)}會議(附午餐): \n時間: {time}  \n主題: 超長期、14天再入院暨住院醫師座談會\n地點: 三樓會議室\n主講者: {speaker}\n參加人員: 全體輪訓PGY、R、Clerk"}
