const crcTable = Uint32Array.from({ length: 256 }, (_, index) => {
  let crc = index;
  for (let bit = 0; bit < 8; bit += 1) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  return crc;
});

function crc32(bytes: Uint8Array) {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = (crc >>> 8) ^ crcTable[(crc ^ byte) & 0xff];
  return (crc ^ 0xffffffff) >>> 0;
}

// The image payloads are already compressed, so ZIP entries use storage mode.
export async function createFrameZip(files: readonly { name: string; data: Blob }[]) {
  const localParts: BlobPart[] = [];
  const centralParts: ArrayBuffer[] = [];
  const encoder = new TextEncoder();
  let offset = 0;
  let directorySize = 0;

  for (const file of files) {
    const name = encoder.encode(file.name);
    const size = file.data.size;
    const checksum = crc32(new Uint8Array(await file.data.arrayBuffer()));
    const local = new ArrayBuffer(30 + name.length);
    const central = new ArrayBuffer(46 + name.length);
    const l = new DataView(local);
    const c = new DataView(central);

    l.setUint32(0, 0x04034b50, true);
    l.setUint16(4, 20, true);
    l.setUint16(6, 0x0800, true);
    l.setUint16(12, 33, true);
    l.setUint32(14, checksum, true);
    l.setUint32(18, size, true);
    l.setUint32(22, size, true);
    l.setUint16(26, name.length, true);
    new Uint8Array(local, 30).set(name);

    c.setUint32(0, 0x02014b50, true);
    c.setUint16(4, 20, true);
    c.setUint16(6, 20, true);
    c.setUint16(8, 0x0800, true);
    c.setUint16(14, 33, true);
    c.setUint32(16, checksum, true);
    c.setUint32(20, size, true);
    c.setUint32(24, size, true);
    c.setUint16(28, name.length, true);
    c.setUint32(42, offset, true);
    new Uint8Array(central, 46).set(name);

    localParts.push(local, file.data);
    centralParts.push(central);
    offset += local.byteLength + size;
    directorySize += central.byteLength;
  }

  const end = new ArrayBuffer(22);
  const view = new DataView(end);
  view.setUint32(0, 0x06054b50, true);
  view.setUint16(8, files.length, true);
  view.setUint16(10, files.length, true);
  view.setUint32(12, directorySize, true);
  view.setUint32(16, offset, true);
  return new Blob([...localParts, ...centralParts, end], { type: "application/zip" });
}
