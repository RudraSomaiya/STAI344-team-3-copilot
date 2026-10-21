# Image prompts for Gemini (Ian Xiaohei style)

Four illustrations for the README, slides and the Thursday review, written with the project's `ian-xiaohei-illustrations` skill (`.claude/skills/`). They are deliberately simple sketches. The exact diagrams are in [`docs/architecture/`](architecture/README.md).

## How to use

1. Open Gemini with image generation, start a new chat for each image, and paste one prompt block as it is.
2. If Gemini asks, choose a 16:9 landscape image.
3. Check the result against the list at the bottom. If labels are misspelled, regenerate once; if one word is wrong, use the edit prompt.
4. Save each image into `assets/jira-board-copilot-illustrations/` with the file name given. If a name is taken, add `-v2`.

| # | Save as | Use | Core idea | Xiaohei does | Labels |
| --- | --- | --- | --- | --- | --- |
| 1 | `01-notes-to-tickets.png` | README top, title slide | Meeting talk becomes approved tickets | Cranks a clothes wringer that flattens talk into ticket cards | meeting talk · new ticket · move to Done · blocked! · you approve |
| 2 | `02-copilot-parts.png` | Architecture slide | Four parts, one pipe system | Sits inside the middle box, routing capsules through pipes | notes · copilot · review · Jira board · only 6 tools |
| 3 | `03-approval-gate.png` | HLD explainer | Nothing reaches Jira without a person | Holds a proposed card at a turnstile that only a person's stamp unlocks | proposed · you approve · rejected · Jira |
| 4 | `04-model-proposes-code-decides.png` | LLD explainer | The model guesses; code checks | Shakes a stack of sieves under a teapot-shaped model | model guesses · match · status words · check · PM-10?! |

## 1. Hero: notes to tickets

```text
Generate one standalone 16:9 horizontal English article illustration.

Visual DNA:
Pure white background. Minimalist black hand-drawn line art. Slightly wobbly pen lines. Lots of empty white space. Sparse red/orange/blue handwritten English annotations. Clean absurd product-sketch feeling. No gradients, no shadows, no paper texture, no complex background, no commercial vector style, no PPT infographic look, no cute mascot poster, no children's illustration, no realistic UI.

Recurring IP character required:
Xiaohei, a small solid-black absurd creature with white dot eyes, tiny thin legs, blank serious expression, slightly uneven hand-drawn body shape. Xiaohei must perform the core conceptual action, not decorate the scene. Make Xiaohei serious, deadpan, and slightly bizarre, not cute.

Theme:
A copilot that turns a team's messy meeting talk into tidy Jira tickets, which a person approves.

Structure type:
Conceptual metaphor

Core idea:
Messy meeting talk goes in; flat, tidy ticket cards come out, and a person approves them.

Composition:
On the left, a loose pile of crumpled speech bubbles and scribbled note scraps. In the center, Xiaohei stands on a small stool, cranking the handle of an old-fashioned clothes wringer with both thin arms, deadpan. The crumpled bubbles feed into the rollers and come out on the right as three flat rectangular ticket cards hanging from a short clothesline with pegs. One card has a tiny checkmark, one has a small arrow, one has a red exclamation mark. At the far right, a plain human hand (only the hand) holds a rubber stamp over the cards. Keep the right third mostly empty white space.

Suggested elements:
crumpled speech bubbles / clothes wringer with crank / clothesline with three ticket cards / human hand with rubber stamp

English handwritten labels:
meeting talk / new ticket / move to Done / blocked! / you approve

Color use:
Black for main line art and Xiaohei. Orange for the path from the wringer to the clothesline. Red only for "blocked!". Blue only for "you approve".

Constraints:
One image explains only one core structure. Keep the main subject around 40%-60% of the canvas. Preserve at least 35% blank white space. Use at most 5-8 short handwritten English labels. Do not write a title in the top-left corner. Do not write the structure type on the image. Do not make it a formal diagram, course slide, or dense explainer. Invent this fresh visual metaphor; do not copy known example compositions. It should be clear but not instructional, interesting but not childish, strange but clean. Do not use Chinese labels.
```

## 2. Architecture: the four parts

```text
Generate one standalone 16:9 horizontal English article illustration.

Visual DNA:
Pure white background. Minimalist black hand-drawn line art. Slightly wobbly pen lines. Lots of empty white space. Sparse red/orange/blue handwritten English annotations. Clean absurd product-sketch feeling. No gradients, no shadows, no paper texture, no complex background, no commercial vector style, no PPT infographic look, no cute mascot poster, no children's illustration, no realistic UI.

Recurring IP character required:
Xiaohei, a small solid-black absurd creature with white dot eyes, tiny thin legs, blank serious expression, slightly uneven hand-drawn body shape. Xiaohei must perform the core conceptual action, not decorate the scene. Make Xiaohei serious, deadpan, and slightly bizarre, not cute.

Theme:
The four parts of a meeting-notes-to-Jira copilot and how they connect.

Structure type:
System fragment

Core idea:
Notes travel through one central box to a review desk, and only then to the Jira board, through a narrow pipe.

Composition:
Four simple objects spaced far apart on white space. Left: a small open notebook. Center: a plain wooden crate with a round porthole; Xiaohei is inside the crate, visible through the porthole and an open side hatch, turning a big valve wheel with both arms to route a small capsule. Top right: a tiny desk with a magnifying glass where a capsule waits. Bottom right: a cork board with three pinned cards. Thin hand-drawn pneumatic tubes connect notebook to crate, crate up to the desk, and desk down to the cork board. The tube into the cork board is visibly narrow, with a small padlock on it.

Suggested elements:
notebook / crate with porthole and valve wheel / review desk with magnifying glass / cork board with pinned cards / narrow tube with padlock

English handwritten labels:
notes / copilot / review / Jira board / only 6 tools

Color use:
Black for main line art and Xiaohei. Orange for the tubes and the capsule's path. Red only for the padlock note "only 6 tools". Blue only for "review".

Constraints:
One image explains only one core structure. Draw only these 4 objects. Keep the main subject around 40%-60% of the canvas. Preserve at least 35% blank white space. Use at most 5-8 short handwritten English labels. Do not write a title in the top-left corner. Do not write the structure type on the image. Do not make it a formal architecture diagram, course slide, or dense explainer. Invent this fresh visual metaphor; do not copy known example compositions. It should be clear but not instructional, interesting but not childish, strange but clean. Do not use Chinese labels.
```

## 3. HLD explainer: the approval gate

```text
Generate one standalone 16:9 horizontal English article illustration.

Visual DNA:
Pure white background. Minimalist black hand-drawn line art. Slightly wobbly pen lines. Lots of empty white space. Sparse red/orange/blue handwritten English annotations. Clean absurd product-sketch feeling. No gradients, no shadows, no paper texture, no complex background, no commercial vector style, no PPT infographic look, no cute mascot poster, no children's illustration, no realistic UI.

Recurring IP character required:
Xiaohei, a small solid-black absurd creature with white dot eyes, tiny thin legs, blank serious expression, slightly uneven hand-drawn body shape. Xiaohei must perform the core conceptual action, not decorate the scene. Make Xiaohei serious, deadpan, and slightly bizarre, not cute.

Theme:
In this copilot, the AI only proposes changes. A person must approve each one before it reaches the Jira board.

Structure type:
Conceptual metaphor

Core idea:
A locked turnstile between the AI and the Jira board opens only when a person stamps the card.

Composition:
Center: a narrow metal turnstile gate, like a subway gate, drawn simply. Xiaohei stands at the gate holding a single ticket card above its head with both thin arms, waiting, deadpan. Above the gate, a plain human hand presses a rubber stamp onto a small pad on the gate; a tiny orange checkmark lights up. Right of the gate: a cork board with two pinned cards and one empty pin. Left, slightly behind Xiaohei, a short queue of two more cards standing on thin legs. Below the gate, a small wastebasket holds one crumpled card. Large empty white space above and to the right.

Suggested elements:
turnstile gate / ticket card held overhead / hand with rubber stamp / cork board / wastebasket with crumpled card

English handwritten labels:
proposed / you approve / rejected / Jira

Color use:
Black for main line art and Xiaohei. Orange for the path through the gate to the board and the checkmark. Red only for "rejected". Blue only for "you approve".

Constraints:
One image explains only one core structure. Keep the main subject around 40%-60% of the canvas. Preserve at least 35% blank white space. Use at most 5-8 short handwritten English labels. Do not write a title in the top-left corner. Do not write the structure type on the image. Do not make it a formal diagram, course slide, or dense explainer. Invent this fresh visual metaphor; do not copy known example compositions. It should be clear but not instructional, interesting but not childish, strange but clean. Do not use Chinese labels.
```

## 4. LLD explainer: the model proposes, code decides

```text
Generate one standalone 16:9 horizontal English article illustration.

Visual DNA:
Pure white background. Minimalist black hand-drawn line art. Slightly wobbly pen lines. Lots of empty white space. Sparse red/orange/blue handwritten English annotations. Clean absurd product-sketch feeling. No gradients, no shadows, no paper texture, no complex background, no commercial vector style, no PPT infographic look, no cute mascot poster, no children's illustration, no realistic UI.

Recurring IP character required:
Xiaohei, a small solid-black absurd creature with white dot eyes, tiny thin legs, blank serious expression, slightly uneven hand-drawn body shape. Xiaohei must perform the core conceptual action, not decorate the scene. Make Xiaohei serious, deadpan, and slightly bizarre, not cute.

Theme:
Inside the copilot, a language model guesses Jira actions from meeting notes, and plain code checks every guess before anyone sees it.

Structure type:
Layered method

Core idea:
The model pours out guesses; three stacked sieves of code catch the bad ones, including a made-up ticket key.

Composition:
Left-center: a large old teapot with a small blue cloud puff on its lid, tilted, pouring a stream of small ticket cards downward. Below it, three round kitchen sieves stacked vertically with gaps between them. Xiaohei stands under the stack, holding the bottom sieve's handle with both thin arms and shaking it, deadpan. In the bottom sieve, one card is stuck and marked with a red question mark, reading "PM-10?!". Below the sieves, a neat small stack of clean cards. Large empty white space on the right side.

Suggested elements:
teapot with small blue cloud / falling ticket cards / three stacked sieves / stuck card "PM-10?!" / neat card stack

English handwritten labels:
model guesses / match / status words / check / PM-10?!

Color use:
Black for main line art and Xiaohei. Blue only for the teapot's cloud and "model guesses". Orange for the path of cards falling through the sieves. Red only for "PM-10?!".

Constraints:
One image explains only one core structure. Keep the main subject around 40%-60% of the canvas. Preserve at least 35% blank white space. Use at most 5-8 short handwritten English labels. Do not write a title in the top-left corner. Do not write the structure type on the image. Do not make it a formal diagram, course slide, or dense explainer. Invent this fresh visual metaphor; do not copy known example compositions. It should be clear but not instructional, interesting but not childish, strange but clean. Do not use Chinese labels.
```

## Fix-up prompts

Remove an unwanted title (attach the image first):

```text
Edit the provided image. Remove only the handwritten title "{text to remove}" and its underline from the top-left corner. Fill that area with the same clean white background, matching the surrounding blank paper. Preserve everything else exactly: characters, labels, paths, line style, composition, aspect ratio, and image quality. Do not add any new text or objects.
```

Xiaohei looks decorative:

```text
Regenerate this illustration with the same core meaning and simple layout, but make Xiaohei more central to the conceptual action. Xiaohei should be doing the strange work that explains the idea, not standing beside the diagram. Keep it clean, sparse, hand-drawn, and not cute.
```

## Check each image before saving

- 16:9 landscape, clean white background, no paper texture or shadows.
- Xiaohei is doing the main action; remove Xiaohei and the idea should stop making sense.
- No title in the top-left corner; at most 5 to 8 short labels, spelled correctly.
- Orange only for the main path, red only for problems, blue only for the person or the AI.
- It reads as a weird sketch first, and the idea lands within a second.

Style credit: Ian Xiaohei Illustrations by Ian ([original](https://github.com/helloianneo/ian-xiaohei-illustrations), [English adaptation](https://github.com/tojileon/ian-xiaohei-illustrations-en)), MIT License.
