export function routeSkeletonKind(pathname = '/') {
  if (/^\/ai(?:\/|$)/.test(pathname)) return 'chat';
  if (/^\/(?:contribute|upload|contact|report-issue|admin|profile)(?:\/|$)/.test(pathname)) return 'form';
  return 'library';
}
