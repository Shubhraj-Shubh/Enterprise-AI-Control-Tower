import { NextResponse } from 'next/server';

export async function POST(request: Request) {
  try {
    const { module, question } = await request.json();
    
    const pyRes = await fetch('http://127.0.0.1:8000/chatbot/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ module, question })
    });
    
    if (!pyRes.ok) throw new Error("Chatbot Backend Failed");
    const pyData = await pyRes.json();
    
    return NextResponse.json({ answer: pyData.answer });
  } catch(error) {
    console.error(error);
    return NextResponse.json({ error: "Chat proxy failed" }, { status: 500 });
  }
}