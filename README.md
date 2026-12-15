# ML_PRACTICE_FINAL_22013437_SUBJECT
22013437 이채원이 생성한 기계학습실습과목의 과제물 제출을 위한 레포짓토리입니다.<br>
실행 전 확인해주시길바랍니다

<br><br><br>
-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
<br><br><br>
1. 데이터 및 수집 코드 구성


데이터는 해당 레포지토리의 `data` 폴더 내에 있습니다.  
`data` 폴더는 다음과 같이 구성되어 있습니다.
<img width="2242" height="500" alt="image" src="https://github.com/user-attachments/assets/97f2b712-69eb-4569-87a9-af3717aeb9b2" />
<br><br><br><br><br>
먼저 `CollectSteamData.py` 코드는 해당 과제물을 위한 데이터를 추출하는 코드입니다.  
만약 해당 코드를 실행하게 되면 2가지의 csv 파일이 생성됩니다.
<br>
<img width="1392" height="116" alt="image" src="https://github.com/user-attachments/assets/e87cbd1e-159e-46dd-919d-b5fe7d5e1571" />

1. `raw_steamspy.csv`  
   - SteamSpy API에서 받아온 게임 목록 원본 데이터입니다.  
   - API 요청 제한이나 네트워크 오류 등의 이유로 데이터 추출 도중 작업이 끊기는 경우를 대비한 진행 상황 세이브용 파일입니다.
   
2. `modified_steam_data.csv`  
   - 수집된 게임 목록에 Steam 공식 리뷰 등급과 상점 상세 메타데이터(예시 : 장르, 카테고리, 지원 언어, OS, 출시일 등)를 결합한 최종 데이터셋입니다.  
   - 분석 노트북의 실제 입력 데이터로 사용됩니다.  
   (발표 자료와 동일한 결과를 재현하려면 `data` 폴더에 업로드된 `modified_steam_data.csv` 파일을 그대로 사용해 주시길바랍니다.)
<br><br><br>
-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
<br><br><br>
2. 분석 코드 파일
분석 코드는 해당 레포지토리의 `notebook` 폴더 내에 있습니다.  
<br><br>
- `ML_PRACTICE_FINAL_22013437.ipynb` : 분석 전체 코드
  <img width="2248" height="404" alt="image" src="https://github.com/user-attachments/assets/27a8fc32-7360-45c3-9e20-3e3916d6c092" />

  <br><br><br>
-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------
<br><br><br>
3. Google Colab 실행 방법


   먼저 `data`폴더에서 `modified_steam_data.csv`를

   `notebook`폴더에서 `ML_PRACTICE_FINAL_22013437.ipynb`를 다운로드합니다.
<br><br><br>
   이후 Google Colab에서 **노트 업로드** 버튼을 누르고 이전에 다운로드하였던  `ML_PRACTICE_FINAL_22013437.ipynb`를 업로드 합니다.
   <img width="2798" height="496" alt="image" src="https://github.com/user-attachments/assets/caa15729-552a-4927-962a-a917ae58d98b" />

   해당 코드를 열었다면 상단 **모두 실행** 버튼을 누릅니다.
<br><br>
   <img width="2790" height="1450" alt="image" src="https://github.com/user-attachments/assets/e0f31f9a-73bf-48e7-8c04-3d233057bad5" />
<br><br>
   첫 번째 코드 셀 실행 시 하단에 나타나는 **[파일 선택]** 버튼을 눌러, 이전에 다운로드한 `modified_steam_data.csv` 파일을 업로드합니다.<br>
   <img width="686" height="144" alt="image" src="https://github.com/user-attachments/assets/c67d8e65-ca6a-4f60-a5c1-79080dc43ec4" />






Colab 환경에서 별도의 `data` 폴더를 만들지 않고, 기본 작업 경로(`/content/`)에 파일을 바로 업로드해야 정상 실행됩니다.

