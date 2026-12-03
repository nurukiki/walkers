import { Global } from '@emotion/react';
import styled from '@emotion/styled';
import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { api, ApiError, clearDeviceToken, pairingCode } from './api.ts';
import type { Pairing } from './api.ts';
import arrow from './assets/continue-arrow.svg';
import { Home } from './home.tsx';
import { MainDevice } from './main-device.tsx';
import { SideDevice } from './side-device.tsx';
import { BrandBar, Button, Buttons, Caption, CodeInput, Detail, Layout, Notice, Page, Steps, base, color, narrow } from './layout.tsx';
import { useAction } from './session.ts';

const resumeKey = 'walkers.resume-main';

function hasMainRole() {
  try { return sessionStorage.getItem(resumeKey) === '1'; }
  catch { return false; }
}

const Choices = styled.div`
  width: 100%;
  max-width: 832px;
  margin: 71px auto 0;
  display: flex;
  flex-direction: column;
  gap: 22px;
  h1 { margin: 0; font-size: 44px; line-height: 1.45; letter-spacing: -.02em; }
  h1:focus { outline: none; }
  > p { margin: 0; color: ${color.muted}; font-size: 20px; line-height: 1.45; }
  ul { display: grid; grid-template-columns: repeat(2, minmax(0, 400px)); gap: 24px; margin: 0; padding: 12px 0 0; list-style: none; }
  ${narrow} { margin-top: 12px; h1 { font-size: 30px; } > p { font-size: 17px; } ul { grid-template-columns: minmax(0, 1fr); gap: 16px; } }
`;
/** Figma ‘Device role / 선택 카드’ */
const RoleCard = styled.button`
  width: 100%;
  min-height: 260px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 27px 28px 26px;
  border: 1px solid ${color.line};
  border-radius: 12px;
  background: ${color.white};
  color: ${color.ink};
  text-align: left;
  line-height: 1.45;
  cursor: pointer;
  strong { font-size: 27px; font-weight: 700; }
  span { color: ${color.muted}; font-size: 18px; white-space: pre-line; }
  em { margin-top: auto; display: flex; justify-content: space-between; align-items: center; color: ${color.red}; font-size: 17px; font-weight: 600; font-style: normal; }
  ${narrow} { min-height: 0; padding: 22px; strong { font-size: 22px; } span { font-size: 16px; } em { margin-top: 12px; } }
`;

function RoleChoice({ onMain, onSide }: { onMain: () => void; onSide: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, []);
  return <>
    <Global styles={base} />
    <BrandBar role="기기 연결" />
    <Page>
      <Steps step={0} />
      <Choices>
        <h1 ref={heading} tabIndex={-1}>어떤 기기로 시작할까요?</h1>
        <p>카메라가 있는 기기 두 대를 준비해 주세요.</p>
        <ul>
          <li><RoleCard onClick={onMain}>
            <strong>메인 기기</strong>
            <span>{'정면을 촬영하고 결과를 확인해요.\nGoogle 로그인으로 시작해요.'}</span>
            <em>로그인하고 시작<img src={arrow} alt="" width={22} height={22} /></em>
          </RoleCard></li>
          <li><RoleCard onClick={onSide}>
            <strong>서브 기기</strong>
            <span>{'옆모습을 함께 촬영해요.\n메인 기기의 6자리 코드로 연결해요.'}</span>
            <em>연결 코드 입력<img src={arrow} alt="" width={22} height={22} /></em>
          </RoleCard></li>
        </ul>
      </Choices>
    </Page>
  </>;
}

function JoinCode({ onJoined, onBack }: { onJoined: (pairing: Pairing) => void; onBack: () => void }) {
  const [code, setCode] = useState('');
  const join = useAction();
  return <Layout role="서브 · 측면" step={0} phase="기기 연결" title="메인 기기의 코드를 입력해 주세요"
    subtitle="메인 화면에 표시된 영문·숫자 6자리로 참여해요." panel="연결 코드 입력" tone="sage" art="devices"
    tag="서브 기기 · 로그인 없이 참여">
    <form onSubmit={(event) => {
      event.preventDefault();
      if (code.length !== 6) return;
      void join.run(async () => {
        try { onJoined(await api.join(code)); }
        catch (err) {
          if (err instanceof ApiError && [401, 403].includes(err.status)) {
            throw new Error('서브 기기 참여가 거부됐어요. 연결 코드를 확인해 주세요.');
          }
          throw err;
        }
      });
    }}>
      <CodeInput id="pairing-code" aria-label="연결 코드" aria-describedby="pairing-hint" value={code}
        onChange={(event) => setCode(pairingCode(event.target.value))} />
      <Caption id="pairing-hint">영문·숫자 6자리 · 붙여넣기 가능</Caption>
      <Detail><strong>코드 위치</strong><small>메인 기기에서 Google 로그인 후 확인할 수 있어요.</small></Detail>
      <Buttons>
        <Button type="submit" disabled={code.length !== 6 || join.busy}>{join.busy ? '연결 중…' : '이 세션에 연결'}</Button>
        <Button type="button" data-secondary disabled={join.busy} onClick={onBack}>역할 다시 선택</Button>
      </Buttons>
      {join.error && <Notice role="alert">{join.error}</Notice>}
    </form>
  </Layout>;
}

type View = 'home' | 'choose' | 'join';

function App() {
  const [main, setMain] = useState(hasMainRole);
  const [view, setView] = useState<View>('home');
  const [pairing, setPairing] = useState<Pairing>();

  useEffect(() => {
    try { sessionStorage.removeItem(resumeKey); }
    catch { /* The app can still run without storage. */ }
  }, []);
  useEffect(() => { window.scrollTo(0, 0); }, [view, main, pairing]);

  function resumeAfterLogin() {
    try {
      sessionStorage.setItem(resumeKey, '1');
    } catch { /* Users can choose the main role again after login. */ }
  }

  if (main) return <MainDevice onBack={() => { setMain(false); setView('choose'); }} onLogin={resumeAfterLogin} />;
  if (pairing) return <SideDevice pairing={pairing} onBack={() => { clearDeviceToken(); setPairing(undefined); setView('choose'); }} />;
  if (view === 'home') return <Home onStart={() => setView('choose')} />;
  if (view === 'join') return <JoinCode onJoined={setPairing} onBack={() => setView('choose')} />;
  return <RoleChoice onMain={() => setMain(true)} onSide={() => setView('join')} />;
}

const root = document.getElementById('root');
if (!root) throw new Error('Walkers root element is missing.');
createRoot(root).render(<App />);
