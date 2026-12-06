import { Global, css, keyframes } from '@emotion/react';
import styled from '@emotion/styled';
import editorial from './assets/campaign-editorial.png';
import { Brand, Button, base, color, narrow } from './layout.tsx';

/** 편집 사진 한 장(4컷)에서 Figma ‘Campaign’ 심볼과 같은 칸을 잘라 쓴다. */
type Shot = 'red' | 'ivory' | 'city' | 'blue';
const shotPosition: Record<Shot, string> = { red: '0%', ivory: '33.333%', city: '66.667%', blue: '100%' };
const Photo = styled.div<{ shot: Shot }>`
  aspect-ratio: 3 / 4;
  background: url(${editorial}) ${({ shot }) => shotPosition[shot]} 0 / 400% 100% no-repeat;
`;

const rise = keyframes`from { transform: translateY(105%); } to { transform: none; }`;
const appear = keyframes`from { opacity: 0; transform: translateY(24px); } to { opacity: 1; transform: none; }`;
const slide = keyframes`from { transform: translateX(0); } to { transform: translateX(-50%); }`;
const motion = css`
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation: none !important; }
  }
`;

const Root = styled.div`
  overflow-x: clip;
  word-break: keep-all;
  ${narrow} { p br { display: none; } }
  > header, > footer, > main > section, > main > div > section { max-width: 1440px; margin-inline: auto; }
`;
const Nav = styled.header`
  height: 96px;
  padding: 0 72px;
  display: flex;
  align-items: center;
  ${narrow} { height: 64px; padding: 0 20px; }
`;
const Hero = styled.section`
  position: relative;
  min-height: 804px;
  padding: 48px 0 0 64px;
  display: grid;
  grid-template-columns: minmax(0, 692fr) minmax(0, 684fr);
  grid-template-rows: 1fr auto;
  ${narrow} { min-height: 0; padding: 12px 20px 0; grid-template-columns: minmax(0, 1fr); }
`;
const Copy = styled.div`
  position: relative;
  z-index: 1;
  h1 { margin: 0; font-weight: 700; line-height: 1.1; }
  h1 > span { display: block; overflow: hidden; }
  h1 > span > span { display: block; animation: ${rise} .8s cubic-bezier(.2, .7, .2, 1) both; }
  .walk { font-size: 126px; color: ${color.ink}; }
  .way { font-size: 102px; color: ${color.red}; > span { animation-delay: .9s; } }
  .lead, .body, .note { animation: ${appear} .7s ease-out 1.2s both; }
  .lead { margin: 30px 0 0 4px; font-size: 31px; font-weight: 600; line-height: 1.1; }
  .body { margin: 26px 0 0 4px; color: ${color.muted}; font-size: 22px; line-height: 1.3; }
  .start { margin: 38px 0 0 4px; width: 242px; min-height: 60px; flex: none; }
  .note { margin: 24px 0 0 4px; color: ${color.muted}; font-size: 16px; font-weight: 500; }
  ${narrow} {
    .walk { font-size: 64px; }
    .way { font-size: 52px; }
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
  padding: 0 4px 56px;
  color: ${color.muted};
  font-size: 17px;
  font-weight: 500;
  ${narrow} { padding: 24px 0 32px; font-size: 14px; }
`;
const About = styled.div`
  background: ${color.pink};
  section { padding: 70px 72px 62px; display: flex; flex-direction: column; gap: 24px; }
  h2 { margin: 0; font-size: 51px; line-height: 1.32; }
  p { margin: 0; color: ${color.muted}; font-size: 23px; line-height: 1.32; }
  ${narrow} { section { padding: 44px 20px; gap: 16px; } h2 { font-size: 32px; } p { font-size: 17px; } }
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
  ${narrow} { padding: 44px 20px; grid-template-columns: minmax(0, 1fr); gap: 44px; h3 { font-size: 24px; } p { font-size: 17px; } }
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
  ol { display: grid; grid-template-columns: repeat(3, minmax(0, 350px)); gap: 96px; margin: 0; padding: 0; list-style: none; }
  h3 { margin: 0 0 12px; font-size: 25px; line-height: 1.32; }
  p { margin: 0; color: ${color.muted}; font-size: 19px; line-height: 1.32; }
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
  ${narrow} { padding: 44px 20px 24px; flex-direction: column; align-items: stretch; h2 { font-size: 30px; } button { width: 100%; } }
`;
const Marquee = styled.div`
  overflow: hidden;
  > div { display: flex; gap: 16px; width: max-content; animation: ${slide} 40s linear infinite; }
  .tile { width: 300px; flex: none; }
  ${narrow} { .tile { width: 180px; } }
`;
const Footer = styled.footer`
  padding: 44px 72px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  p { margin: 0; width: 500px; color: ${color.muted}; font-size: 20px; font-weight: 500; }
  ${narrow} { padding: 32px 20px; p { width: auto; font-size: 15px; } }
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

const loop: Shot[] = ['red', 'ivory', 'city', 'blue'];

export function Home({ onStart, onHistory }: { onHistory: () => void; onStart: () => void }) {
  return <Root>
    <Global styles={[base, motion]} />
    <Nav><Brand height={36} /><Button data-secondary style={{marginLeft:"auto"}} onClick={onHistory}>저장한 워킹 결과</Button></Nav>
    <main>
      <Hero>
        <Copy>
          <h1 aria-label="Walk your way.">
            <span className="walk" aria-hidden="true"><span>WALK</span></span>
            <span className="way" aria-hidden="true"><span>YOUR WAY.</span></span>
          </h1>
          <p className="lead">걸음부터 스타일까지, 나답게.</p>
          <p className="body">내 걸음의 습관을 발견하고,<br />오늘의 착장을 내 취향에 맞춰보세요.</p>
          <Start className="start" onClick={onStart}>워커스 시작하기</Start>
          <p className="note">카메라가 있는 기기 두 대로 시작해요.</p>
        </Copy>
        <Stage aria-hidden="true">
          <div className="field" />
          <Photo shot="blue" className="shot blue" />
          <Photo shot="ivory" className="shot ivory" />
          <Photo shot="red" className="shot red" />
        </Stage>
        <Prompt><span>나의 걸음으로, Walkers.</span><span>아래에서 워커스를 만나보세요 ↓</span></Prompt>
      </Hero>
      <About><section>
        <h2>내가 걷는 모습,<br />직접 본 적 있나요?</h2>
        <p>워커스는 촬영한 움직임을 분석해 걸음의 특징을 보여주고,<br />내가 선호하는 스타일과 오늘의 착장을 함께 살펴보는 서비스예요.</p>
      </section></About>
      <Features>
        <article>
          <div className="head"><h3>움직임을 이해하는 워킹 분석</h3><span>WALK</span></div>
          <p>정면과 측면에서 촬영한 영상으로 관절의 움직임,<br />보폭, 상체 안정성, 발걸음 리듬을 확인해요.</p>
          <div className="pair" aria-hidden="true"><Photo shot="city" /><Photo shot="blue" /></div>
        </article>
        <article>
          <div className="head"><h3>취향을 발견하는 패션 피드백</h3><span>STYLE</span></div>
          <p>선호하는 스타일을 고르고 착장을 따로 촬영해요.<br />색 조합과 실루엣, 코디 아이디어를 함께 살펴봐요.</p>
          <div className="pair" aria-hidden="true"><Photo shot="ivory" /><Photo shot="red" /></div>
        </article>
      </Features>
      <Rule />
      <Ready><section>
        <h2>준비는 간단하게.</h2>
        <ol>
          <li><h3>기기 두 대 연결</h3><p>메인 기기에서 로그인하고,<br />서브 기기에 연결 코드를 입력하세요.</p></li>
          <li><h3>평소처럼 걷고 촬영</h3><p>정면과 측면에 카메라를 놓고<br />자연스럽게 걸어 보세요.</p></li>
          <li><h3>나만의 피드백 확인</h3><p>영상을 보며 요약 카드를 열어 보세요.<br />패션 평가는 원하는 경우 추가해요.</p></li>
        </ol>
      </section></Ready>
      <Closing><h2>Every step. Your style.</h2><Start onClick={onStart}>시작하기</Start></Closing>
      <Marquee aria-hidden="true"><div>{[...loop, ...loop, ...loop, ...loop].map((shot, index) => <Photo key={index} shot={shot} className="tile" />)}</div></Marquee>
    </main>
    <Footer><Brand height={36} /><p>나의 걸음으로, Walkers.</p></Footer>
  </Root>;
}
