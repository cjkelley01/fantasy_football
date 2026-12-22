import type {BackgroundRunRecord} from "../types/api";

export function sameSavedBuild(first:BackgroundRunRecord["build"],second:BackgroundRunRecord["build"]) {
  return first.package_version===second.package_version && first.build_revision===second.build_revision &&
    first.revision_status===second.revision_status;
}
