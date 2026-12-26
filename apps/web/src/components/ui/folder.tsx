import type { ReactNode } from "react";

import type { TabColour } from "@/lib/roles";

export const TAB_BACKGROUND: Record<TabColour, string> = {
  yellow: "bg-tab-yellow",
  pink: "bg-tab-pink",
  green: "bg-tab-green",
  plain: "bg-tab-plain",
};

interface Props {
  /** A label for the tab. Without one, the title itself is written on the tab. */
  tab?: string;
  colour: TabColour;
  title: string;
  children: ReactNode;
}

/** One sheet of paper in a folder, with a coloured tab on top. */
export function Folder({ tab, colour, title, children }: Props) {
  return (
    <section>
      {tab ? (
        <p className={`folder-tab inline-block ${TAB_BACKGROUND[colour]}`}>{tab}</p>
      ) : (
        <h1 className={`folder-tab inline-block text-xl font-bold ${TAB_BACKGROUND[colour]}`}>
          {title}
        </h1>
      )}
      <div className="border-line rounded-md rounded-tl-none border bg-white p-5 sm:p-7">
        {tab && <h1 className="mb-4 text-2xl font-bold">{title}</h1>}
        {children}
      </div>
    </section>
  );
}
