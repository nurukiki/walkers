import { Global, css } from '@emotion/react';
import styled from '@emotion/styled';
import { useEffect, useRef } from 'react';
import type { InputHTMLAttributes, ReactNode, RefObject } from 'react';
import brand from './assets/brand-walkers.svg';
import expand from './assets/expand.svg';
import mediaFront from './assets/media-front.svg';
import mediaOutfit from './assets/media-outfit.svg';
import mediaPair from './assets/media-pair.svg';
import mediaPose from './assets/media-pose.svg';
import mediaSide from './assets/media-side.svg';

export type Tone = 'pink' | 'sage' | 'stone';
export type Art = 'intro' | 'devices' | 'standing' | 'walking' | 'motion' | 'outfit';

/** Figma ‘컬러 참조’ 토큰 */
export const color = {
  paper: '#fffbfb',
  pink: '#ffc8c8',
  fog: '#f8f4f5',
  line: '#e9dfe2',
  ink: '#1e1a1c',
  muted: '#6e6468',
  red: '#d95f6b',
  video: '#161418',
  walking: '#0d9488',
  fashion: '#7c3aed',
  warning: '#f59e0b',
  trail: '#575952',
  separator: '#858780',
  white: '#fff',
};
const stageTone: Record<Tone, string> = { pink: color.pink, sage: color.fog, stone: color.fog };
const media: Record<Art, string> = {
  intro: mediaPair, devices: mediaPair, standing: mediaFront, walking: mediaSide, motion: mediaPose, outfit: mediaOutfit,
};
/** 모바일 기준: 768px 이하에서는 모든 다단 배치를 세로 1열로 바꾼다. */
export const narrow = '@media (max-width: 768px)';
/** 태블릿 폭: 2열을 유지하되 여백과 간격을 줄여 넘치지 않게 한다. */
export const medium = '@media (max-width: 1100px)';

export const base = css`
  :root {
    font-family: "Inter", "Pretendard", "Apple SD Gothic Neo", "Noto Sans KR", system-ui, sans-serif;
    color: ${color.ink};
    background: ${color.paper};
    line-height: 1.4;
    font-synthesis: none;
  }
  /* 모든 요소: 테두리 포함 크기 계산, 한글은 어절 단위 줄바꿈, 긴 영문·URL만 예외적으로 끊는다. */
  *, *::before, *::after { box-sizing: border-box; word-break: keep-all; overflow-wrap: break-word; }
  html, body { max-width: 100%; overflow-x: clip; }
  body { margin: 0; min-width: 280px; background: ${color.paper}; }
  img, video, canvas, svg { max-width: 100%; }
  button, input, select { font: inherit; }
  button, a, select { -webkit-tap-highlight-color: transparent; }
  :focus-visible { outline: 2px solid ${color.ink}; outline-offset: 2px; }
`;

const Bar = styled.header`
  max-width: 1440px;
  height: 78px;
  margin: auto;
  padding: 0 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  > span { min-width: 0; color: ${color.muted}; font-size: 17px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  ${medium} { padding: 0 32px; }
  ${narrow} { height: 60px; padding: 0 20px; > span { font-size: 15px; } }
`;
export function Brand({ height = 30 }: { height?: number }) {
  return <img src={brand} alt="Walkers" width={126} height={30} style={{ display: 'block', width: height * 4.2, height }} />;
}
export function BrandBar({ role }: { role?: string }) {
  return <Bar><Brand />{role && <span>{role}</span>}</Bar>;
}

export const Page = styled.main`
  max-width: 1440px;
  margin: auto;
  padding: 34px 64px 64px;
  display: flex;
  flex-direction: column;
  gap: 26px;
  ${medium} { padding: 28px 32px 56px; }
  ${narrow} { padding: 20px 20px 48px; gap: 20px; }
`;
const Trail = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  font-size: 17px;
  ol { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; list-style: none; margin: 0; padding: 0; color: ${color.trail}; }
  li:not(:first-of-type)::before { content: "›"; margin-right: 12px; color: ${color.separator}; }
  li[aria-current] { color: ${color.red}; font-weight: 700; }
  > span { color: ${color.muted}; font-weight: 600; white-space: nowrap; }
  ol { counter-reset: step; }
  li { counter-increment: step; }
  ${narrow} {
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    font-size: 15px;
    /* 좁은 화면에서는 현재 단계만 ‘1 / 4 기기 연결’로 보여 주고, 나머지는 보조기기용으로 남긴다. */
    li:not([aria-current]) { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    li[aria-current]::before { content: counter(step) " / 4"; margin-right: 8px; color: ${color.separator}; font-weight: 600; }
    > span { font-size: 14px; }
  }
`;
export function Steps({ step, phase }: { step: number; phase?: string }) {
  return <Trail>
    <nav aria-label="체험 단계">
      <ol>{['기기 연결', '카메라 설정', '워킹 촬영', '결과 확인'].map((label, index) =>
        <li key={label} aria-current={step === index ? 'step' : undefined}>{label}</li>)}</ol>
    </nav>
    {phase && <span>{phase}</span>}
  </Trail>;
}
export const Heading = styled.div`
  display: flex;
  flex-direction: column;
  gap: 7px;
  h1 { margin: 0; font-size: 43px; font-weight: 700; line-height: 1.4; letter-spacing: -.02em; word-break: keep-all; }
  h1:focus { outline: none; }
  p { margin: 0; color: ${color.muted}; font-size: 21px; word-break: keep-all; }
  ${medium} { h1 { font-size: 36px; } p { font-size: 19px; } }
  ${narrow} { h1 { font-size: 28px; } p { font-size: 17px; } }
`;
const Grid = styled.div`
  display: grid;
  grid-template-columns: minmax(0, 660fr) minmax(0, 582fr);
  align-items: start;
  gap: 54px;
  ${medium} { gap: 28px; }
  ${narrow} { grid-template-columns: minmax(0, 1fr); gap: 20px; }
`;
const Visual = styled.div`
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-width: 0;
`;

const StageBox = styled.div<{ tone: Tone }>`
  position: relative;
  isolation: isolate;
  display: grid;
  place-items: center;
  background: ${({ tone }) => stageTone[tone]};
  border-radius: 12px;
  overflow: hidden;
  aspect-ratio: 660 / 506;
  > img { grid-area: 1 / 1; display: block; width: 93.9%; height: auto; margin-top: 8.7%; }
  > video, > canvas { grid-area: 1 / 1; display: block; width: 100%; height: 100%; }
  > video { object-fit: contain; background: ${color.video}; }
  > canvas { position: absolute; inset: 0; pointer-events: none; }
`;
const Tag = styled.span`
  position: absolute;
  z-index: 1;
  top: 12px;
  left: 20px;
  border-radius: 6px;
  padding: 7px 13px;
  background: ${color.white};
  color: ${color.ink};
  font-size: 15px;
  font-weight: 600;
  max-width: calc(100% - 40px);
  white-space: pre-line;
  ${narrow} { top: 10px; left: 10px; padding: 5px 10px; font-size: 13px; }
`;
const Card = styled.section`
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
  border-radius: 12px;
  padding: 24px 27px;
  background: ${color.white};
  h2 { margin: 0; padding-bottom: 16px; border-bottom: 1px solid ${color.line}; font-size: 28px; font-weight: 700; line-height: 1.4; }
  p { margin: 0; color: ${color.muted}; font-size: 17px; word-break: keep-all; }
  dl { margin: 0; }
  dt { font-weight: 600; }
  dd { margin: 2px 0 14px; color: ${color.muted}; word-break: keep-all; }
  dd:last-child { margin-bottom: 0; }
  form { display: flex; flex-direction: column; gap: 16px; }
  form > label { display: block; font-size: 17px; font-weight: 600; }
  ${medium} { padding: 22px; h2 { font-size: 24px; } }
  ${narrow} { padding: 20px; h2 { font-size: 22px; } }
`;
export const Buttons = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  ${narrow} { flex-direction: column; flex-wrap: nowrap; }
`;
const buttonCss = css`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 1 1 200px;
  max-width: 320px;
  min-height: 54px;
  padding: 8px 16px;
  border: 0;
  border-radius: 8px;
  background: ${color.ink};
  color: ${color.white};
  font-size: 18px;
  font-weight: 600;
  text-decoration: none;
  text-align: center;
  cursor: pointer;
  &[data-secondary] { background: ${color.fog}; color: ${color.ink}; }
  &[aria-pressed="true"] { background: ${color.pink}; color: ${color.ink}; }
  &:disabled { background: ${color.fog}; color: ${color.muted}; cursor: not-allowed; }
  ${narrow} { flex: none; width: 100%; max-width: none; font-size: 16px; }
`;
export const Button = styled.button(buttonCss);
export const Link = styled.a(buttonCss);
export const Detail = styled.div`
  display: flex;
  flex-direction: column;
  gap: 4px;
  strong { display: block; font-size: 20px; font-weight: 600; }
  small { color: ${color.muted}; font-size: 17px; word-break: keep-all; }
  label { font-size: 17px; }
  ul { margin: 0; padding-left: 1.2em; color: ${color.muted}; }
`;
export const Notice = styled.div`
  padding: 12px 14px;
  border-radius: 8px;
  background: ${color.pink};
  color: ${color.ink};
  font-size: 16px;
  font-weight: 500;
  overflow-wrap: anywhere;
  &[role="status"] { background: ${color.fog}; }
`;
/** 연결 코드 여섯 칸: 한 입력값을 표시하는 부품이라 모바일에서도 한 줄을 유지하고, 폭에 맞춰 칸 크기를 줄인다. */
const chips = css`
  container-type: inline-size;
  width: 100%;
  max-width: 407px;
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 7px;
  span {
    display: grid;
    place-items: center;
    aspect-ratio: 1;
    border-radius: 6px;
    background: ${color.fog};
    font-size: min(31px, 7.6cqi);
    font-weight: 600;
  }
  ${narrow} { gap: 6px; }
`;
export const Code = styled.div(chips);
export const Caption = styled.small`
  margin-top: -6px;
  color: ${color.muted};
  font-size: 16px;
  font-weight: 500;
`;

const CodeBox = styled.div`
  position: relative;
  ${chips}
  &:focus-within span[data-active] { box-shadow: inset 0 0 0 2px ${color.ink}; }
  input {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    opacity: 0;
    cursor: text;
  }
`;
/** 접근 가능한 입력 하나를 여섯 칸으로 표시한다. 붙여넣기는 입력값 정규화로 처리한다. */
export function CodeInput({ value, length = 6, ...props }: { value: string; length?: number } & Omit<InputHTMLAttributes<HTMLInputElement>, 'value'>) {
  return <CodeBox>
    {Array.from({ length }, (_, index) =>
      <span key={index} aria-hidden="true" data-active={index === Math.min(value.length, length - 1) ? '' : undefined}>{value[index] ?? ''}</span>)}
    <input value={value} maxLength={length} autoCapitalize="characters" spellCheck={false} autoComplete="off" {...props} />
  </CodeBox>;
}

export const Input = styled.input`
  width: 100%;
  min-height: 54px;
  border: 0;
  border-radius: 8px;
  background: ${color.fog};
  color: inherit;
  padding: 8px 16px;
  font-size: 18px;
  font-weight: 600;
`;
export const Select = styled.select`
  width: 100%;
  min-height: 54px;
  margin-top: 6px;
  padding: 8px 16px;
  border: 0;
  border-radius: 8px;
  background: ${color.fog};
  color: inherit;
  font-size: 18px;
  font-weight: 600;
`;
export const Metrics = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr));
  gap: 12px;
  ${narrow} { grid-template-columns: minmax(0, 1fr); }
`;
/** Figma ‘Feedback card’: 첫 카드는 넓은 요약, 선택한 카드는 분홍 면으로 표시한다. */
export const MetricTile = styled.button`
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-height: 136px;
  border: 1px solid ${color.fog};
  border-radius: 8px;
  padding: 15px 18px;
  color: inherit;
  background: ${color.fog};
  font: inherit;
  line-height: 1.35;
  text-align: left;
  overflow-wrap: anywhere;
  &::after {
    content: "";
    position: absolute;
    top: 17px;
    right: 18px;
    width: 17px;
    height: 17px;
    background: url(${expand}) center / 17px 17px no-repeat;
  }
  &:first-of-type { grid-column: 1 / -1; strong { font-size: 29px; } }
  ${narrow} { min-height: 0; &:first-of-type strong { font-size: 24px; } }
  &:not(:disabled) { cursor: pointer; }
  &[aria-pressed="true"] { background: ${color.pink}; border-color: ${color.pink}; }
  small { padding-right: 24px; color: ${color.muted}; font-size: 15px; font-weight: 600; }
  strong { font-size: 22px; font-weight: 700; }
  span { color: ${color.muted}; font-size: 15px; }
`;

interface LayoutProps {
  role?: string;
  step: number;
  phase: string;
  title: string;
  subtitle: string;
  panel: string;
  tone: Tone;
  art: Art;
  tag: string;
  stage?: ReactNode;
  beneath?: ReactNode;
  children?: ReactNode;
}

export function Layout({ role = '공통', step, phase, title, subtitle, panel, tone, art, tag, stage, beneath, children }: LayoutProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus({ preventScroll: true }); }, [title]);
  return <>
    <Global styles={base} />
    <BrandBar role={role} />
    <Page>
      <Steps step={step} phase={phase} />
      <Heading><h1 ref={heading} tabIndex={-1}>{title}</h1><p>{subtitle}</p></Heading>
      <Grid>
        <Visual>
          <StageBox tone={tone}><Tag>{tag}</Tag>{stage || <img src={media[art]} alt="" width={620} height={440} />}</StageBox>
          {beneath}
        </Visual>
        <Card aria-label={panel}><h2>{panel}</h2>{children}</Card>
      </Grid>
    </Page>
  </>;
}

export function LivePreview({ stream, videoRef, label }: { stream: MediaStream; videoRef: RefObject<HTMLVideoElement | null>; label: string }) {
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    video.srcObject = stream;
    return () => { video.srcObject = null; };
  }, [stream, videoRef]);
  return <video ref={videoRef} aria-label={label} autoPlay playsInline muted />;
}
