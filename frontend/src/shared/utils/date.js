import dayjs from 'dayjs'
import timezone from 'dayjs/plugin/timezone'
import utc from 'dayjs/plugin/utc'

dayjs.extend(utc)
dayjs.extend(timezone)

export const DEFAULT_TIME_ZONE =
  import.meta.env.VITE_DEFAULT_TIMEZONE || 'Asia/Shanghai'

const ZONE_SUFFIX_PATTERN = /(?:z|[+-]\d{2}:?\d{2})$/i

export function toZonedTime(value, timeZone = DEFAULT_TIME_ZONE) {
  if (value === null || value === undefined || value === '') return null

  if (
    typeof value === 'string' &&
    !ZONE_SUFFIX_PATTERN.test(value.trim())
  ) {
    const zoned = dayjs.tz(value.trim(), timeZone)
    return zoned.isValid() ? zoned : null
  }

  const parsed = dayjs(value)
  return parsed.isValid() ? parsed.tz(timeZone) : null
}

export function formatDateTime(
  value,
  format = 'YYYY-MM-DD HH:mm:ss',
  timeZone = DEFAULT_TIME_ZONE,
) {
  return toZonedTime(value, timeZone)?.format(format) || '-'
}

export function currentDateTime(
  format = 'YYYY-MM-DD HH:mm:ss',
  timeZone = DEFAULT_TIME_ZONE,
) {
  return dayjs().tz(timeZone).format(format)
}
