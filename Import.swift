import Foundation
import PDFKit
import Vision
import ImageIO

struct Page: Encodable {
    let page: Int
    let method: String
    let text: String
}

func recognize(_ image: CGImage) throws -> String {
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US"]
    request.usesLanguageCorrection = true
    try VNImageRequestHandler(cgImage: image).perform([request])
    return (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
        .joined(separator: "\n")
}

func stop(_ message: String) -> Never {
    FileHandle.standardError.write(Data(message.utf8))
    exit(2)
}

let data = FileHandle.standardInput.readDataToEndOfFile()
var pages: [Page] = []
if data.starts(with: Data("%PDF-".utf8)) {
    guard let pdf = PDFDocument(data: data), !pdf.isLocked, pdf.pageCount > 0,
          pdf.pageCount <= 40 else { stop("Use an unlocked PDF of 1–40 pages.") }
    for i in 0..<pdf.pageCount {
        autoreleasepool {
            guard let p = pdf.page(at: i) else { stop("Unreadable PDF page.") }
            let text = (p.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            if text.filter({ $0.isLetter }).count >= 24 {
                pages.append(Page(page:i+1, method:"PDF text", text:text))
                return
            }
            let box = p.bounds(for: .cropBox)
            let side = max(box.width, box.height)
            guard side.isFinite, side > 0 else { stop("Invalid PDF dimensions.") }
            let scale = min(3, 2600 / side)
            let size = CGSize(width:box.width * scale, height:box.height * scale)
            let thumb = p.thumbnail(of:size, for:.cropBox)
            guard let cg = thumb.cgImage(forProposedRect:nil, context:nil, hints:nil)
                else { stop("Cannot render page.") }
            let ocr = (try? recognize(cg)) ?? ""
            pages.append(Page(page:i+1, method:ocr.isEmpty ? "Check page" : "OCR",
                              text:ocr.isEmpty ? text : ocr))
        }
    }
} else {
    let options: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways:true,
        kCGImageSourceThumbnailMaxPixelSize:3200, kCGImageSourceCreateThumbnailWithTransform:true]
    guard let src = CGImageSourceCreateWithData(data as CFData, nil),
          CGImageSourceGetCount(src) == 1,
          let cg = CGImageSourceCreateThumbnailAtIndex(src,0,options as CFDictionary)
        else { stop("Use a PDF or a single PNG, JPEG or HEIC image.") }
    guard let text = try? recognize(cg), !text.isEmpty else { stop("No readable text. Try a sharper scan.") }
    pages.append(Page(page:1, method:"OCR", text:text))
}
FileHandle.standardOutput.write(try JSONEncoder().encode(pages))
