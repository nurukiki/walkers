import { Global, css, keyframes } from '@emotion/react';
import styled from '@emotion/styled';
import { useEffect, useId, useRef, useState } from 'react';
import editorial from './assets/campaign-editorial.png';
import y2k from './assets/campaign-y2k.webp';
import cute from './assets/campaign-cute.webp';
import sporty from './assets/campaign-sporty.webp';
import gorpcore from './assets/campaign-gorpcore.webp';
import { Brand, Button, base, color, medium, narrow } from './layout.tsx';

// 기존 네 컷은 원본 시트의 위치를 유지하고, 새 화보는 개별 이미지로 표시한다.
const photos = {
  red: `url(${editorial}) 0% 0 / 400% 100%`,
  ivory: `url(${editorial}) 33.333% 0 / 400% 100%`,
  city: `url(${editorial}) 66.667% 0 / 400% 100%`,
  blue: `url(${editorial}) 100% 0 / 400% 100%`,
  y2k: `url(${y2k}) center / cover`,
  cute: `url(${cute}) center / cover`,
  sporty: `url(${sporty}) center / cover`,
  gorpcore: `url(${gorpcore}) center / cover`,
};
type Shot = keyof typeof photos;
const Photo = styled.div<{ shot: Shot }>`
  aspect-ratio: 3 / 4;
  background: ${({ shot }) => photos[shot]} no-repeat;
`;

const rise = keyframes`from { transform: translateY(105%); } to { transform: none; }`;
const appear = keyframes`from { opacity: 0; transform: translateY(24px); } to { opacity: 1; transform: none; }`;
const slide = keyframes`from { transform: translateX(0); } to { transform: translateX(-50%); }`;
const motion = css`
  @media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; transition: none !important; }
  }
  [id] { scroll-margin-top: 16px; }
`;

const Root = styled.div`
  overflow-x: clip;
  /* 줄바꿈 태그 앞에 공백을 두어, 좁은 화면에서 숨겨도 어절이 붙지 않는다. */
  ${medium} { p br { display: none; } }
  > header, > footer, > main > section, > main > div > section { max-width: 1440px; margin-inline: auto; }
`;
const Nav = styled.header`
  position: relative;
  z-index: 10;
  height: 96px;
  padding: 0 72px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  > a { display: block; flex: none; border-radius: 4px; }
  .toggle { display: none; }
  ul { display: flex; align-items: center; gap: 36px; margin: 0; padding: 0; list-style: none; }
  ul a, ul button { color: ${color.ink}; font: inherit; font-size: 17px; font-weight: 600; text-decoration: none; white-space: nowrap; }
  ul button { min-height: 44px; padding: 0 20px; border: 0; border-radius: 8px; background: ${color.ink}; color: ${color.white}; cursor: pointer; }
  ${medium} { padding: 0 32px; ul { gap: 24px; } }
  ${narrow} {
    height: 64px;
    padding: 0 20px;
    /* 모바일: 메뉴를 햄버거 버튼 뒤로 접고, 펼치면 헤더 아래에 세로 목록으로 연다. */
    .toggle {
      display: grid;
      place-content: center;
      gap: 5px;
      width: 44px;
      height: 44px;
      margin-right: -10px;
      border: 0;
      border-radius: 8px;
      background: transparent;
      cursor: pointer;
    }
    .toggle span { display: block; width: 22px; height: 2px; border-radius: 1px; background: ${color.ink}; transition: transform .2s, opacity .2s; }
    .toggle[aria-expanded="true"] span:nth-of-type(1) { transform: translateY(7px) rotate(45deg); }
    .toggle[aria-expanded="true"] span:nth-of-type(2) { opacity: 0; }
    .toggle[aria-expanded="true"] span:nth-of-type(3) { transform: translateY(-7px) rotate(-45deg); }
    ul {
      position: absolute;
      top: 100%;
      left: 0;
      right: 0;
      flex-direction: column;
      align-items: stretch;
      gap: 0;
      padding: 8px 20px 20px;
      background: ${color.paper};
      border-bottom: 1px solid ${color.line};
      box-shadow: 0 12px 24px rgb(30 26 28 / .08);
    }
    ul:not([data-open]) { display: none; }
    ul a { display: flex; align-items: center; min-height: 52px; border-bottom: 1px solid ${color.line}; font-size: 18px; }
    ul button { width: 100%; min-height: 52px; margin-top: 16px; font-size: 17px; }
  }
`;
const Hero = styled.section`
  position: relative;
  min-height: 804px;
  padding: 48px 0 0 64px;
  display: grid;
  grid-template-columns: minmax(0, 692fr) minmax(0, 684fr);
  grid-template-rows: 1fr auto;
  ${medium} { min-height: 0; padding: 32px 0 0 32px; }
  ${narrow} { padding: 12px 20px 0; grid-template-columns: minmax(0, 1fr); }
`;
const Copy = styled.div`
  position: relative;
  z-index: 1;
  h1 { margin: 0; font-weight: 700; line-height: 1.1; }
  h1 > span { display: block; overflow: hidden; }
  h1 > span > span { display: block; animation: ${rise} .8s cubic-bezier(.2, .7, .2, 1) both; }
  .walk { font-size: clamp(56px, 8.75vw, 126px); color: ${color.ink}; }
  .way { font-size: clamp(46px, 7.08vw, 102px); color: ${color.red}; > span { animation-delay: .9s; } }
  .lead, .body, .note { animation: ${appear} .7s ease-out 1.2s both; }
  .lead { margin: 30px 0 0 4px; font-size: 31px; font-weight: 600; line-height: 1.1; }
  .body { margin: 26px 0 0 4px; color: ${color.muted}; font-size: 22px; line-height: 1.3; }
  .start { margin: 38px 0 0 4px; width: 242px; min-height: 60px; flex: none; }
  .note { margin: 24px 0 0 4px; color: ${color.muted}; font-size: 16px; font-weight: 500; }
  ${medium} { .lead { font-size: 26px; } .body { font-size: 19px; } }
  ${narrow} {
    .walk { font-size: clamp(48px, 16vw, 72px); }
    .way { font-size: clamp(39px, 13vw, 58px); }
    .lead { font-size: 22px; margin-top: 20px; }
    .body { font-size: 17px; margin-top: 14px; }
    .start { margin-top: 24px; width: 100%; }
  }
`;
const Stage = styled.div`
  position: relative;
  aspect-ratio: 684 / 686;
  align-self: start;
  margin-top: -42px;
  .field { position: absolute; left: 8.77%; top: 5.1%; width: 91.23%; height: 84.55%; background: ${color.pink}; }
  .shot { position: absolute; animation: ${appear} .9s ease-out both; }
  .blue { left: 48.4%; top: 6.6%; width: 37.7%; rotate: 7deg; animation-delay: .35s; }
  .ivory { left: 41.6%; top: 40.6%; width: 41.2%; rotate: -7deg; animation-delay: .5s; }
  .red { left: 2.78%; top: 17.35%; width: 48.25%; animation-delay: .2s; }
  ${narrow} { margin: 28px 0 0; width: 100%; }
`;
const Prompt = styled.div`
  grid-column: 1 / -1;
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 40px 4px 56px;
  color: ${color.muted};
  font-size: 17px;
  font-weight: 500;
  ${medium} { padding-right: 32px; }
  ${narrow} { padding: 24px 0 32px; flex-direction: column; gap: 6px; font-size: 15px; }
`;
const About = styled.div`
  background: ${color.pink};
  section { padding: 70px 72px 62px; display: flex; flex-direction: column; gap: 24px; }
  h2 { margin: 0; font-size: 51px; line-height: 1.32; }
  p { margin: 0; color: ${color.muted}; font-size: 23px; line-height: 1.32; }
  ${medium} { section { padding: 56px 32px; } h2 { font-size: 42px; } p { font-size: 20px; } }
  ${narrow} { section { padding: 44px 20px; gap: 16px; } h2 { font-size: 30px; } p { font-size: 17px; } }
`;
const Features = styled.section`
  padding: 74px 72px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 72px;
  article { display: flex; flex-direction: column; gap: 22px; }
  .head { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; }
  h3 { margin: 0; font-size: 33px; line-height: 1.32; }
  .head span { color: ${color.red}; font-size: 18px; font-weight: 600; }
  p { margin: 0; color: ${color.muted}; font-size: 21px; line-height: 1.32; }
  .pair { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  ${medium} { padding: 56px 32px; gap: 36px; h3 { font-size: 26px; } p { font-size: 18px; } }
  ${narrow} { padding: 44px 20px; grid-template-columns: minmax(0, 1fr); gap: 44px; .head { flex-direction: column; gap: 4px; } .pair { grid-template-columns: minmax(0, 1fr); } h3 { font-size: 24px; } p { font-size: 17px; } }
`;
const Rule = styled.hr`
  max-width: 1296px;
  margin: 0 auto;
  border: 0;
  border-top: 1px solid ${color.line};
`;
const Ready = styled.div`
  background: ${color.fog};
  section { padding: 64px 72px 74px; }
  h2 { margin: 0 0 38px; font-size: 46px; line-height: 1.32; }
  ol { display: grid; grid-template-columns: repeat(3, minmax(0, 350px)); gap: clamp(32px, 6.67vw, 96px); margin: 0; padding: 0; list-style: none; }
  h3 { margin: 0 0 12px; font-size: 25px; line-height: 1.32; }
  p { margin: 0; color: ${color.muted}; font-size: 19px; line-height: 1.32; }
  ${medium} { section { padding: 56px 32px; } h2 { font-size: 38px; } h3 { font-size: 21px; } p { font-size: 17px; } }
  ${narrow} { section { padding: 44px 20px; } h2 { font-size: 30px; margin-bottom: 24px; } ol { grid-template-columns: minmax(0, 1fr); gap: 24px; } h3 { font-size: 20px; } p { font-size: 16px; } }
`;
const Closing = styled.section`
  padding: 62px 72px 30px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  h2 { margin: 0; font-size: 49px; line-height: 1.32; }
  button { width: 220px; flex: none; }
  ${medium} { padding: 52px 32px 28px; h2 { font-size: 38px; } }
  ${narrow} { padding: 44px 20px 24px; flex-direction: column; align-items: stretch; h2 { font-size: 30px; } button { width: 100%; } }
`;
const Marquee = styled.div`
  overflow: hidden;
  > div { display: flex; width: max-content; animation: ${slide} 40s linear infinite; }
  .sequence { display: flex; gap: 16px; padding-right: 16px; }
  .tile { width: 300px; flex: none; }
  ${narrow} { .tile { width: 180px; } }
`;
const Footer = styled.footer`
  padding: 44px 72px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  p { margin: 0; width: 500px; max-width: 100%; color: ${color.muted}; font-size: 20px; font-weight: 500; }
  ${medium} { padding: 36px 32px; p { width: auto; font-size: 17px; } }
  ${narrow} { padding: 32px 20px; flex-direction: column; align-items: flex-start; p { font-size: 15px; } }
`;
const Start = styled.button`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 56px;
  border: 0;
  border-radius: 8px;
  background: ${color.ink};
  color: ${color.white};
  font-size: 18px;
  font-weight: 600;
  cursor: pointer;
`;

const loop: Shot[] = ['red', 'y2k', 'ivory', 'cute', 'city', 'sporty', 'blue', 'gorpcore'];

function selectFieldPhotos(): Shot[] {
  const storageKey = 'walkers.home.fieldPhotos';
  let previous: string[] = [];
  try {
    previous = sessionStorage.getItem(storageKey)?.split(',').slice(0, 3) ?? [];
  } catch { /* 저장소가 제한된 환경에서도 화보를 표시한다. */ }

  const pool = loop.filter((shot) => !previous.includes(shot));
  const selected: Shot[] = [];
  while (selected.length < 3) {
    const index = Math.floor(Math.random() * pool.length);
    selected.push(pool.splice(index, 1)[0]);
  }
  try {
    sessionStorage.setItem(storageKey, selected.join(','));
  } catch { /* 현재 페이지에서는 선택한 세 컷을 그대로 사용한다. */ }
  return selected;
}

// 메뉴를 열거나 홈으로 돌아와도 현재 페이지의 사진은 유지한다.
const fieldPhotos = selectFieldPhotos();

const sections = [{ id: 'about', label: '소개' }, { id: 'features', label: '기능' }, { id: 'ready', label: '준비' }];

/** 상단 메뉴: 넓은 화면에서는 가로로 펼치고, 768px 이하에서는 햄버거 버튼으로 접는다. */
type HomeActions = { onStart: () => void; onHistory: () => void };

function Menu({ onStart, onHistory }: HomeActions) {
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const header = useRef<HTMLElement>(null);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent | PointerEvent) => {
      if (event instanceof KeyboardEvent) {
        if (event.key !== 'Escape') return;
        toggle.current?.focus();
      } else if (header.current?.contains(event.target as Node)) return;
      setOpen(false);
    };
    const wide = window.matchMedia('(min-width: 769px)');
    const reset = () => { if (wide.matches) setOpen(false); };
    document.addEventListener('keydown', close);
    document.addEventListener('pointerdown', close);
    wide.addEventListener('change', reset);
    return () => {
      document.removeEventListener('keydown', close);
      document.removeEventListener('pointerdown', close);
      wide.removeEventListener('change', reset);
    };
  }, [open]);
  return <Nav ref={header}>
    <a href="#top" aria-label="Walkers 처음으로" onClick={() => setOpen(false)}><Brand height={36} /></a>
    <nav aria-label="주요 메뉴">
      <button ref={toggle} type="button" className="toggle" aria-expanded={open} aria-controls={menuId}
        aria-label={open ? '메뉴 닫기' : '메뉴 열기'} onClick={() => setOpen((value) => !value)}>
        <span /><span /><span />
      </button>
      <ul id={menuId} data-open={open ? '' : undefined}>
        {sections.map(({ id, label }) => <li key={id}><a href={`#${id}`} onClick={() => setOpen(false)}>{label}</a></li>)}
        <li><Button type="button" data-secondary onClick={() => { setOpen(false); onHistory(); }}>저장한 워킹 결과</Button></li>
        <li><button type="button" onClick={() => { setOpen(false); onStart(); }}>시작하기</button></li>
      </ul>
    </nav>
  </Nav>;
}

export function Home({ onStart, onHistory }: HomeActions) {
  return <Root id="top">
    <Global styles={[base, motion]} />
    <Menu onStart={onStart} onHistory={onHistory} />
    <main>
      <Hero>
        <Copy>
          <h1 aria-label="Walk your way.">
            <span className="walk" aria-hidden="true"><span>WALK</span></span>
            <span className="way" aria-hidden="true"><span>YOUR WAY.</span></span>
          </h1>
          <p className="lead">걸음부터 스타일까지, 나답게.</p>
          <p className="body">내 걸음의 습관을 발견하고, <br />오늘의 착장을 내 취향에 맞춰보세요.</p>
          <Start className="start" onClick={onStart}>워커스 시작하기</Start>
          <p className="note">카메라가 있는 기기 두 대로 시작해요.</p>
        </Copy>
        <Stage aria-hidden="true">
          <div className="field" />
          <Photo shot={fieldPhotos[0]} className="shot blue" />
          <Photo shot={fieldPhotos[1]} className="shot ivory" />
          <Photo shot={fieldPhotos[2]} className="shot red" />
        </Stage>
        <Prompt><span>나의 걸음으로, Walkers.</span><span>아래에서 워커스를 만나보세요 ↓</span></Prompt>
      </Hero>
      <About id="about"><section>
        <h2>내가 걷는 모습, <br />직접 본 적 있나요?</h2>
        <p>워커스는 촬영한 움직임을 분석해 걸음의 특징을 보여주고, <br />내가 선호하는 스타일과 오늘의 착장을 함께 살펴보는 서비스예요.</p>
      </section></About>
      <Features id="features">
        <article>
          <div className="head"><h3>움직임을 이해하는 워킹 분석</h3><span>WALK</span></div>
          <p>정면과 측면에서 촬영한 영상으로 관절의 움직임, <br />보폭, 상체 안정성, 발걸음 리듬을 확인해요.</p>
          <div className="pair" aria-hidden="true"><Photo shot="city" /><Photo shot="blue" /></div>
        </article>
        <article>
          <div className="head"><h3>취향을 발견하는 패션 피드백</h3><span>STYLE</span></div>
          <p>선호하는 스타일을 고르고 착장을 따로 촬영해요. <br />색 조합과 실루엣, 코디 아이디어를 함께 살펴봐요.</p>
          <div className="pair" aria-hidden="true"><Photo shot="ivory" /><Photo shot="red" /></div>
        </article>
      </Features>
      <Rule />
      <Ready id="ready"><section>
        <h2>준비는 간단하게.</h2>
        <ol>
          <li><h3>기기 두 대 연결</h3><p>메인 기기에서 로그인하고, <br />서브 기기에 연결 코드를 입력하세요.</p></li>
          <li><h3>평소처럼 걷고 촬영</h3><p>정면과 측면에 카메라를 놓고 <br />자연스럽게 걸어 보세요.</p></li>
          <li><h3>나만의 피드백 확인</h3><p>영상을 보며 요약 카드를 열어 보세요. <br />패션 평가는 원하는 경우 추가해요.</p></li>
        </ol>
      </section></Ready>
      <Closing><h2>Every step. Your style.</h2><Start onClick={onStart}>시작하기</Start></Closing>
      <Marquee aria-hidden="true">
        <div>{[0, 1].map((copy) => (
          <div key={copy} className="sequence">
            {loop.map((shot) => <Photo key={shot} shot={shot} className="tile" />)}
          </div>
        ))}</div>
      </Marquee>
    </main>
    <Footer><Brand height={36} /><p>나의 걸음으로, Walkers.</p></Footer>
  </Root>;
}
