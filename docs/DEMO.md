# DALRO 시연 가이드

화면에는 거리·시간·경사·환경 패널티 수치를 표시합니다. 추천·상세·결과 화면의 긴 추천 근거, 계산식·가중치 설명, 반복 주의 문구는 표시하지 않습니다. 더미 코스와 모의 러닝·기록은 짧은 표시로 구분합니다. 데이터 해석과 알고리즘 범위는 구현 문서에서 확인합니다.

환경 패널티 아래에는 선택 목적에 대한 한 줄 설명을 표시합니다. 0~1 범위에서 1/3 미만은 ‘잘 맞아요’, 2/3 미만은 ‘어느 정도 만족해요’로 설명하고, 그 이상은 부적합하다고 단정하는 문구를 표시하지 않습니다. PACE는 페이스 유지, POWER는 경사 선호, NIGHT는 가로등 근접 조건을 설명합니다. 이는 수치 범위의 화면 해석이며 데이터 분포로 검증한 등급이나 주행 난이도 판정이 아닙니다. 미측정은 별도로 안내합니다.

POWER·NIGHT 실추천은 같은 모드의 용산구 도로망 평균 패널티 이하인 코스를 낮은 순서로 보여 줍니다. 결과가 비면 출발지·거리 또는 목적지를 바꿉니다. 남산 둘레길 5km Loop로 두 모드를 시연할 수 있습니다. [추천 비교 기록](2026-12-01-POWER-NIGHT-패널티우선추천.md)

1. `npm ci` → `npm run web` 또는 `npm run start:go`. 기본은 키 없이 열리는 팀 공간정보 다크 지도입니다. `EXPO_PUBLIC_MAP_STYLE=kakao`의 실제 native 카카오 지도는 [개발 앱 설치 가이드](NATIVE-MAPS.md)를 따른 뒤 `npm run start:dev`로 엽니다. Native 키가 설정된 Expo Go에서는 지도 설치 안내의 `시연 지도 보기`로 더미 시연을 계속할 수 있습니다.
2. 홈에서 PACE·POWER·NIGHT 중 고릅니다. GREEN은 준비 중이라 선택할 수 없습니다. POWER 실추천은 아래 실서버 설정이 필요하며, 지형 경사 선호형 시제품입니다.
3. 별도 러닝 방식 화면에서 `Loop` / `Straight`를 고릅니다. 다음 설정 화면에서 Loop는 출발지와 거리(3/5/7/10km·직접 입력 1~20km), Straight는 출발지와 목적지를 선택합니다. 장소는 검색하거나 시연 장소 3곳(이촌·남산·용산가족공원)에서 고릅니다. 용산구 밖 장소(예: "강남")를 고르면 베타 범위 안내 alert가 뜹니다. Straight는 첫 번째 추천 코스의 예상 거리를 표시하며 두 장소를 교환하면 다시 계산합니다. `코스 추천받기`를 누릅니다. 별도 시간대 선택은 없으며 NIGHT는 야간, PACE·POWER는 주간 조건으로 자동 요청합니다. 이전 저장값에도 같은 규칙을 적용합니다.
4. 큰 지도와 가로 카드에서 추천 1~3을 고릅니다. 선택한 목적에 맞는 더미 후보 세 개이며, 카드·추천 번호·지도 경로를 선택할 수 있습니다.
5. `이 코스로 달리기` → 러닝 준비에서 하트로 코스 저장 → `러닝 시작`.
6. `시연 도구`를 펼쳐 `시연 1분 이동`, `완주 시연`을 사용합니다. `일시정지`하면 `계속하기` / `러닝 종료`가 나타납니다. 완주하면 자동 정지합니다.
7. 종료하면 결과 리포트가 바로 나옵니다. 거리·시간·페이스·지도·목적별 코스 환경 설명을 확인하고 `기록 저장`을 누릅니다. 저장 전 결과와 저장한 기록은 새로고침 후에도 남습니다.
8. 기록을 눌러 결과를 다시 확인하거나 `같은 코스 다시 달리기`를 선택합니다. 마이의 `저장한 코스`에서도 다시 시작할 수 있습니다.

탭은 **기록 / 런닝(홈) / 마이** 3개입니다. 가운데 녹색 런닝 탭은 목적 선택 홈을 엽니다. 홈에는 현재 출발지·거리·시간대, 모의 기록 요약, 기록/저장 코스 바로가기가 있습니다. 목적을 누르면 탭 바깥의 방식 선택으로, 조건 요약은 마지막 방식의 설정으로 바로 이동합니다. 진행 중 세션이 있으면 홈/준비 화면에서 이어갈 수 있습니다. 저장 전 결과가 있으면 새 러닝 전에 저장 또는 버리기를 선택합니다.

앱을 완전히 다시 열면 진행 중 주행은 초기화하며 완료 기록·저장 전 결과·즐겨찾기·조건은 복원합니다. 현재 위치·주소 검색은 연결하지 않으며, 용산구 시연 장소 사이의 Loop와 Straight 더미 코스를 제공합니다. 자세한 변경 사항은 [화면 흐름 결정 문서](2026-10-06-러닝-화면-흐름.md)를 참고하세요.

설명: mock 모드의 경로/환경 수치는 가상입니다. PACE는 아래 `hybrid` 모드에서 팀 전처리 실데이터로 추천합니다. GPS는 연결하지 않았습니다. 기본 배경은 팀 실자료의 DEM·등고선·도로망·공원을 표시하는 공간정보 다크 지도입니다. mock 코스는 더미로 구분합니다. `EXPO_PUBLIC_MAP_STYLE=kakao`와 JavaScript 키를 설정하면 카카오 배경을 사용합니다. 설정은 [카카오 지도 가이드](KAKAO-MAPS.md)를 참고하세요. PACE는 hybrid 모드에서 실자료 기반 서버 추천을 사용합니다.

```sh
npm run export:web
node scripts/serve-demo.mjs
# http://localhost:4173
```

시연 서버는 로컬용입니다. 실제 웹 호스팅은 상세 URL 직접 진입을 위해 SPA fallback이 필요합니다.

## PACE 실데이터 시연 (2026-10-27)

1. [server/README.md](../server/README.md)대로 노션 zip을 받아 임포트하고 `uvicorn dalro_api.main:app --host 0.0.0.0`을 실행합니다.
2. 웹: `EXPO_PUBLIC_DATA_SOURCE=hybrid EXPO_PUBLIC_API_URL=http://localhost:8000 npm run web -- --clear`. 휴대폰 Expo Go를 쓰려면 같은 Wi-Fi에서 `EXPO_PUBLIC_API_URL=http://<맥 IP>:8000`으로 설정합니다. `EXPO_PUBLIC_*`는 번들에 인라인되므로 mock ↔ hybrid를 바꿀 때는 `--clear`로 Metro 캐시를 비웁니다. 비우지 않으면 이전 모드가 남습니다(export도 같음).
3. PACE → Loop → 출발지·거리 → `코스 추천받기`. 실제 용산구 도로를 따르는 후보 2~3개가 나옵니다. 카드에는 지형 경사, 신호 부착대 수, 용산구 평균과 비교한 근거가 표시되고, 하단에 "실제 도로 자료로 만든 실험 추천"이 보입니다.
4. 베타에서는 다른 목적을 선택할 수 없습니다. 선택 코스의 신호 부착대 위치는 공간정보 지도에 빨간 점으로 표시되며 추천 1·2·3 선택에 따라 바뀝니다.
5. 장소 검색: `출발지 선택`에서 "효창"처럼 검색해 용산구 안 도로·공원을 고릅니다. 서버에 카카오 REST 키를 넣으면 역·건물 이름도 검색됩니다([server/README.md](../server/README.md)).
6. 설명 포인트: 비용식은 팀 AHP 가중치(0.83/0.17, α=3)를 재현한 것입니다. 경사는 지형 경사입니다. 미군기지 내부 도로는 제외했습니다. 실제 안전 보장이나 현장 검증 결과가 아닙니다.

검증: 서버 pytest 14개, 실데이터 묶음 `validate-data.ts` PASS, 앱 `npm run check`(vitest 58개)를 통과했습니다. `hybrid` 웹 export와 uvicorn을 Chrome으로 확인했습니다(PACE 추천·상세 직접 진입·모의 러닝 시작·POWER 더미 유지, 페이지 오류 0건). 실제 기기와 카카오 실지도 위 확인은 하지 않았습니다.

## 2026-10-06 검증

- `npm run check`: 타입·lint·단위 테스트 55개·전달 데이터·명령 가드 통과.
- 웹/iOS/Android JS export 통과. Native 마커 변경을 적용하려면 새 개발 앱이 필요합니다. Xcode/iPhoneOS SDK·Android SDK가 없어 APK/IPA 컴파일과 실제 기기 테스트는 수행하지 못했습니다.
- `npx expo install --check`: 로컬 SDK 57 `bundledNativeModules.json` 기준으로 의존성 일치. 오프라인이므로 원격 버전 조회는 하지 못했습니다.
- `PLAYWRIGHT_CHROME=1 npx playwright test`: 모바일/데스크톱 전체 18개 시나리오 검증 완료(전체 실행에서 기존 16개 통과, Straight 테스트의 숨겨진 화면 선택을 수정한 후 해당 2개 재실행 통과). 3탭 순서·가운데 런닝 홈 복귀·방식 선택·Straight 출발/도착·교환·새로고침·결과 저장·조건/기록/저장 코스 바로가기를 포함합니다. 전용 Chromium 실행 파일이 없어 설치된 Chrome을 사용했습니다. 카카오 SDK는 모사하며 실제 키 인증·지도 타일 성공을 검증한 것은 아닙니다.
- 검사에서 발견한 카드 선택 되돌림을 수정했습니다. 추천 번호/지도 선택 시 가로 카드 위치를 즉시 맞추며, 실제 상세 URL과 결과의 거리·점수까지 확인합니다.

웹 export는 `dist/`를 정리하므로 iOS/Android export와 동시에 실행하지 마세요. native export가 필요하면 웹 export가 끝난 후 실행합니다.

## Vercel 시연 배포

루트의 `vercel.json`은 PACE 실서버를 같은 배포의 `/api`에 연결하는 hybrid 웹 빌드를 만듭니다. Python Function은 고정 공간자료에서 임시 SQLite를 복원하며, 세부 실행·자료 갱신은 [Vercel + SQLite 시연 배포](2026-10-28-Vercel-SQLite-시연배포.md)를 참고하세요. 상세 URL 직접 진입과 새로고침은 SPA rewrite로 처리합니다. [Expo 공식 Vercel 배포 가이드](https://docs.expo.dev/guides/publishing-websites/#vercel)를 따릅니다.

- Vercel에서 저장소를 가져오고 Framework Preset은 `Other`, Root Directory는 저장소 루트(`./`)로 둡니다. 설치·빌드 명령과 출력 폴더는 `vercel.json`에 지정되어 있습니다.
- 현재 `package.json`의 Node.js 범위는 `>=22.14.0`이므로 Vercel에서는 기본 `24.x`를 사용할 수 있습니다. 로컬 웹 검증은 `22.14.0`에서 했습니다. `22.x`로 고정하려면 `package.json`의 engines 범위도 함께 변경해야 합니다. [Vercel Node.js 버전 규칙](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions)을 참고하세요.
- 로컬에서 배포하려면 프로젝트 루트에서 `npx vercel`을 실행하고 계정·프로젝트를 연결합니다.
- 키 없이도 공간정보 다크 지도로 시연할 수 있습니다. 카카오 지도를 쓰려면 `EXPO_PUBLIC_MAP_STYLE=kakao`와 함께 Vercel 환경 변수에 `EXPO_PUBLIC_KAKAO_MAP_JS_KEY`를 설정하고 배포 도메인을 카카오에 등록한 뒤 다시 빌드합니다. 자세한 설정은 [카카오 지도 가이드](KAKAO-MAPS.md)를 참고하세요.
- 로컬 빌드: `EXPO_PUBLIC_DATA_SOURCE=mock npm run export:web`. 확인: `node scripts/serve-demo.mjs` → `http://localhost:4173`.

`dist/`는 Git에 넣지 않습니다. 저장소를 통한 배포에서는 Vercel이 다시 빌드합니다.
Git 연동 배포는 원격 저장소의 커밋을 사용하므로 로컬 커밋 후 해당 브랜치에 push해야 변경된 `vercel.json`이 반영됩니다.

## POWER 실데이터 시연 (2026-11-29)

서버를 재시작하고 앱을 `EXPO_PUBLIC_DATA_SOURCE=hybrid EXPO_PUBLIC_API_URL=http://localhost:8000 EXPO_PUBLIC_SERVER_PURPOSES=PACE,POWER npm run web -- --clear`로 실행합니다. POWER → Loop → 남산 둘레길 → 5km → 추천 → 상세 → 모의 러닝 → 기록 저장 순서입니다. Straight에서는 첫 추천의 거리를 미리 보여줍니다. 이 모드는 팀 첨부의 지형 경사 선호 비용식을 재현한 시제품으로 실제 상승고도나 운동 강도는 산출하지 않습니다. [가중치·실험·검증·발표자료](2026-11-29-POWER-구현과검증.md)를 참고하세요. 이번 구현은 로컬 상태이며 배포하지 않았습니다.

## NIGHT 실데이터 시연 (2026-11-30)

서버를 재시작하고 앱을 `EXPO_PUBLIC_DATA_SOURCE=hybrid EXPO_PUBLIC_API_URL=http://localhost:8000 EXPO_PUBLIC_SERVER_PURPOSES=PACE,POWER,NIGHT npm run web -- --clear`로 실행합니다. NIGHT → Loop → 남산 둘레길 → 5km → 추천 → 상세 → 모의 러닝 → 기록 저장 순서입니다. NIGHT는 등록 가로등20m 이내의 경로 길이를 선호하는 시제품이며 실제 밝기·점등·안전을 확인하지 않습니다. 가중치70/20/10과20m는 시연 가정입니다. 가로등 자료가 없으면503, NIGHT 주간 API 요청은422입니다. [가중치·데이터·비교·검증](2026-11-30-NIGHT-구현과검증.md)을 참고하세요. 배포·실기·GPS·현장 검증은 하지 않았습니다.
