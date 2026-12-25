// Verification only. The CLI never links CoreGraphics or loads this script.
import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

func bitmap(_ w:Int, _ h:Int)->CGContext {
    CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
              space:CGColorSpace(name:CGColorSpace.sRGB)!,
              bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
}
func save(_ image:CGImage, _ path:String){
    let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath:path) as CFURL, UTType.png.identifier as CFString,1,nil)!
    CGImageDestinationAddImage(dest,image,nil)
    precondition(CGImageDestinationFinalize(dest))
}
func preview(_ doc:CGPDFDocument,_ n:Int)->CGImage{
    precondition(doc.numberOfPages==2)
    let page=doc.page(at:n)!
    let box=page.getBoxRect(.mediaBox)
    let height=2160, width=Int((2160*box.width/box.height).rounded())
    let ctx=bitmap(width,height)
    let rect=CGRect(x:0,y:0,width:width,height:height)
    ctx.scaleBy(x:rect.width/box.width,y:rect.height/box.height)
    ctx.translateBy(x:-box.minX,y:-box.minY)
    ctx.interpolationQuality = .high
    ctx.drawPDFPage(page)
    return ctx.makeImage()!
}
func pair(_ images:[CGImage],_ name:String) {
    let w=images[0].width,h=images[0].height
    let ctx=bitmap(w*2+12,h+44)
    ctx.setFillColor(gray:0.13,alpha:1)
    ctx.fill(CGRect(x:0,y:0,width:ctx.width,height:ctx.height))
    for (i,img) in images.enumerated(){
        precondition(img.width==w && img.height==h)
        let x=i*(w+12)
        ctx.draw(img,in:CGRect(x:x,y:0,width:w,height:h))
        let label=(i==0 ? "v1.9.0    /    ":"Rust    /    ")+name
        let attrs:[NSAttributedString.Key:Any]=[
            .init(kCTFontAttributeName as String):CTFontCreateWithName("Helvetica" as CFString,19,nil),
            .init(kCTForegroundColorAttributeName as String):CGColor(gray:0.95,alpha:1)]
        let text=NSAttributedString(string:label,attributes:attrs)
        ctx.textPosition=CGPoint(x:x+16,y:h+15)
        CTLineDraw(CTLineCreateWithAttributedString(text),ctx)
    }
    save(ctx.makeImage()!,"build/m1-previews/legacy/\(name).png")
}
let legacy = ["museum","editorial","celestial","celestial-pine","archive"]
let modern = ["folio","oriental","horizon","meridian","folio-blue","oriental-en","horizon-sunset","meridian-gold"]
let dest = "build/m1-previews/new-editions/"
func read(_ engine:String,_ name:String)->CGPDFDocument {
    let url = URL(fileURLWithPath:"build/m1/\(engine)/\(name).pdf")
    return CGPDFDocument(url as CFURL)!
}
func overview(_ pages:[CGImage],_ labels:[String],_ path:String) {
    let cols = 4, pad = 48, w = 1065, h = 1500, caption = 92
    let rows = pages.count / cols
    let ctx=bitmap(cols*(w+pad)+pad,rows*(h+caption)+pad)
    ctx.setFillColor(red:0.91,green:0.90,blue:0.88,alpha:1)
    ctx.fill(CGRect(x:0,y:0,width:ctx.width,height:ctx.height))
    ctx.interpolationQuality = .high
    for (i,page) in pages.enumerated() {
        let x = pad + i % cols * (w+pad), y = caption + (rows-1-i/cols)*(h+caption)
        ctx.saveGState()
        ctx.setShadow(offset:CGSize(width:0,height:-5),blur:15,color:CGColor(gray:0,alpha:0.18))
        ctx.draw(page,in:CGRect(x:x,y:y,width:w,height:h))
        ctx.restoreGState()
        let attrs:[NSAttributedString.Key:Any]=[
            .init(kCTFontAttributeName as String):CTFontCreateWithName("PingFangSC-Medium" as CFString,33,nil),
            .init(kCTForegroundColorAttributeName as String):CGColor(gray:0.16,alpha:1)]
        let line = CTLineCreateWithAttributedString(NSAttributedString(string:labels[i],attributes:attrs))
        ctx.textPosition=CGPoint(x:CGFloat(x)+CTLineGetPenOffsetForFlush(line,0.5,Double(w)),y:CGFloat(y-57))
        CTLineDraw(line,ctx)
    }
    save(ctx.makeImage()!,path)
}
if CommandLine.arguments.dropFirst().first == "--pdf" {
    for path in CommandLine.arguments.dropFirst(2) {
        let url = URL(fileURLWithPath: path)
        let doc = CGPDFDocument(url as CFURL)!
        for n in 1...2 {
            let page = preview(doc, n)
            save(page, url.deletingPathExtension().path + "-page\(n).png")
            print(url.lastPathComponent, n, page.width, page.height)
        }
    }
    exit(0)
}
if !CommandLine.arguments.contains("--new") {
    for name in legacy {
        let docs=["python","rust"].map{read($0,name)}
        for n in 1...2 {
            let pages=docs.map{preview($0,n)}
            pair(pages,"\(name)-page\(n)")
            print(name,n,pages[1].width,pages[1].height)
        }
    }
}
if !CommandLine.arguments.contains("--legacy") {
    var covers=[CGImage]()
    for name in modern {
        let doc=read("rust",name)
        for n in 1...2 {
            let page=preview(doc,n)
            if n==1 { covers.append(page) }
            save(page,dest+"\(name)-page\(n).png")
            print(name,n,page.width,page.height)
        }
    }
    let labels=["活版典籍   /   Folio","东方素笺   /   Oriental","天际   /   Horizon","子午   /   Meridian",
                "活版典籍   ·   青花","东方素笺   ·   英文横排","天际   ·   落日","子午   ·   鎏金"]
    overview(covers,labels,dest+"overview.png")
}
