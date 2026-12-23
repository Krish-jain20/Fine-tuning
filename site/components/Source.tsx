import { file } from "@/lib/site";

export function Source({ paths }: { paths: string[] }) {
  return (
    <p className="mt-3 text-[13px] text-muted">
      Source:{" "}
      {paths.map((path, index) => (
        <span key={path}>
          {index > 0 && ", "}
          <a className="link break-all" href={file(path)}>
            {path}
          </a>
        </span>
      ))}
    </p>
  );
}
