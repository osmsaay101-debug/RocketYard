#include "UI/RYKeyMark.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Core/RYKeys.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SceneComponent.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "GameFramework/PlayerController.h"
#include "UI/RYKit.h"
#include "UI/RYScrapStyle.h"
#include "UI/RocketYardUIBuilder.h"

namespace
{
	// the key's picture with its shadow; the middle of the key is the middle of the cell
	constexpr float KeyCellWide = 84.f;
	constexpr float KeyCellHigh = 80.f;
	constexpr float KeyRingSize = 132.f;
	/** A place that moves less than this on its thing (cm) is the same one: what breathes or sways does not shake the key */
	constexpr float SamePlace = 8.f;

	const TCHAR* const HoldWords = TEXT("BASILI TUT");

	bool HasDigit(const FString& Text)
	{
		for (const TCHAR C : Text)
		{
			if (FChar::IsDigit(C))
			{
				return true;
			}
		}
		return false;
	}

	/** Takes what stands between Open and Close out of the text; From: where to look on */
	bool TakeOut(FString& Text, TCHAR Open, TCHAR Close, FString& OutInside)
	{
		const int32 Start = Text.Find(FString::Chr(Open));
		const int32 End = Start == INDEX_NONE ? INDEX_NONE : Text.Find(FString::Chr(Close), ESearchCase::CaseSensitive, ESearchDir::FromStart, Start);
		if (End == INDEX_NONE)
		{
			return false;
		}
		OutInside = Text.Mid(Start + 1, End - Start - 1).TrimStartAndEnd();
		Text = (Text.Left(Start).TrimEnd() + TEXT(" ") + Text.Mid(End + 1).TrimStart()).TrimStartAndEnd();
		return true;
	}

	/** Of "Eriyor: %40 | Ocakta: 3" the first that counts something; empty when it only explains */
	FString CountOf(const FString& Inside)
	{
		TArray<FString> Pieces;
		Inside.ParseIntoArray(Pieces, TEXT("|"));
		for (const FString& Piece : Pieces)
		{
			if (HasDigit(Piece) && !Piece.Contains(TEXT("^")))
			{
				return Piece.TrimStartAndEnd();
			}
		}
		return FString();
	}

	FKey KeyNamed(const FString& Name)
	{
		const FString Upper = RYScrap::Upper(Name);
		return Upper == TEXT("SOL TIK") ? EKeys::LeftMouseButton : Upper == TEXT("SAĞ TIK") ? EKeys::RightMouseButton : Upper == TEXT("SPACE") || Upper == TEXT("BOŞLUK") ? EKeys::SpaceBar : FKey(*Name);
	}

	void Finish(FRYKeyPart& Part, FString Text)
	{
		const bool bKey = !Part.Key.IsEmpty();
		FString Inside;
		if (bKey)
		{
			while (TakeOut(Text, TEXT('('), TEXT(')'), Inside))
			{
				if (const FString Count = CountOf(Inside); !Count.IsEmpty())
				{
					Part.Tag = Count;
				}
				else if (const FString Upper = RYScrap::Upper(Inside); Upper.Contains(TEXT("KAPALI")) || Upper.Contains(TEXT("AĞIR")))
				{
					Part.Note = RYKit::Sentence(Inside);
					Part.bOff = Part.bOff || Upper.Contains(TEXT("KAPALI"));
				}
			}
			while (TakeOut(Text, TEXT('['), TEXT(']'), Inside)) // "[1 Odun]"
			{
				Part.Tag = Part.Tag.IsEmpty() ? Inside : Part.Tag + TEXT("  ") + Inside;
			}
		}
		Text = Text.TrimStartAndEnd();

		const FString Upper = RYScrap::Upper(Text);
		const int32 Hold = Upper.Find(HoldWords);
		if (bKey && Upper.EndsWith(TEXT("LAZIM"))) // what he lacks
		{
			int32 Colon = INDEX_NONE;
			Text.FindLastChar(TEXT(':'), Colon);
			const FString Lacks = Text.Mid(Colon + 1).TrimStartAndEnd();
			if (HasDigit(Lacks))
			{
				Part.Tag = Lacks.LeftChop(5).TrimEnd();
				Part.bOff = Part.bPoor = true;
			}
			else
			{
				Part.Note = RYKit::Sentence(Lacks);
			}
			Text = Text.Left(FMath::Max(Colon, 0)).TrimEnd();
		}
		else if (Hold != INDEX_NONE && Upper.Len() == Text.Len())
		{
			const FString Before = Text.Left(Hold).TrimStartAndEnd();
			FString After = Text.Mid(Hold + FCString::Strlen(HoldWords)).TrimStartAndEnd();
			if (After.RemoveFromStart(TEXT(":")) && (Before.IsEmpty() || Before.EndsWith(TEXT("!"))))
			{
				Part.bHold = true;
				After.TrimStartInline();
				if (!After.IsEmpty())
				{
					After = RYScrap::Upper(After.Left(1)) + After.Mid(1);
				}
				Text = Before.IsEmpty() ? After : Before + TEXT(" ") + After;
			}
		}
		else if (bKey)
		{
			// "KALDIR: ALTIN KLOZET": the name goes over the key. Whom a pass goes to stays beside it
			int32 Colon = INDEX_NONE;
			if (Text.FindChar(TEXT(':'), Colon) && !Upper.StartsWith(TEXT("PAS:")))
			{
				Part.Name = RYKit::Sentence(Text.Mid(Colon + 1).TrimStartAndEnd());
				Text = Text.Left(Colon);
			}
		}
		Part.Words = RYKit::Sentence(Text.TrimStartAndEnd());
	}
}

TArray<FRYKeyPart> RYKeyMarks::Read(const FString& Line)
{
	FString Text = Line;
	// "(ELİN BOŞKEN [SOL TIK]: OTUR)": a key that does nothing now
	for (int32 From = 0;;)
	{
		const int32 Open = Text.Find(TEXT("("), ESearchCase::CaseSensitive, ESearchDir::FromStart, From);
		const int32 Close = Open == INDEX_NONE ? INDEX_NONE : Text.Find(TEXT(")"), ESearchCase::CaseSensitive, ESearchDir::FromStart, Open);
		if (Close == INDEX_NONE)
		{
			break;
		}
		if (Text.Mid(Open, Close - Open).Contains(TEXT("[")))
		{
			Text = Text.Left(Open) + Text.Mid(Close + 1);
			From = Open;
		}
		else
		{
			From = Close + 1;
		}
	}

	// a new piece at every key, at " - " and " | " with room round them, and at two blanks or more; not inside brackets
	TArray<FString> Pieces;
	FString Now;
	auto Cut = [&Pieces, &Now]()
	{
		Now.TrimStartAndEndInline();
		while (Now.StartsWith(TEXT("-")) || Now.StartsWith(TEXT("|")))
		{
			Now = Now.Mid(1).TrimStart();
		}
		if (!Now.IsEmpty())
		{
			Pieces.Add(Now);
		}
		Now.Reset();
	};
	int32 Deep = 0;
	for (int32 i = 0; i < Text.Len(); ++i)
	{
		const TCHAR C = Text[i];
		if (C == TEXT('[') && Deep == 0 && i + 1 < Text.Len() && !FChar::IsDigit(Text[i + 1]))
		{
			Cut();
		}
		Deep += C == TEXT('(') || C == TEXT('[') ? 1 : C == TEXT(')') || C == TEXT(']') ? -1 : 0;
		if (Deep == 0 && C == TEXT(' ') && i + 1 < Text.Len() && Text[i + 1] == TEXT(' '))
		{
			Cut();
			continue;
		}
		Now.AppendChar(C);
	}
	Cut();

	TArray<FRYKeyPart> Parts;
	for (FString& Piece : Pieces)
	{
		FRYKeyPart Part;
		if (Piece.StartsWith(TEXT("[")) && Piece.Len() > 1 && !FChar::IsDigit(Piece[1]))
		{
			int32 End = INDEX_NONE;
			if (Piece.FindChar(TEXT(']'), End))
			{
				Part.Key = Piece.Mid(1, End - 1);
				Piece = Piece.Mid(End + 1).TrimStart();
				if (Piece.StartsWith(TEXT(":")))
				{
					Piece = Piece.Mid(1).TrimStart();
				}
			}
		}
		else if (Parts.Num() > 0 && !Parts.Last().Key.IsEmpty())
		{
			if (Piece.StartsWith(TEXT("(")) && Piece.EndsWith(TEXT(")")))
			{
				// "KALDIR: KAZAN   (3/8)" belongs to the key before it
				if (const FString Count = CountOf(Piece.Mid(1, Piece.Len() - 2)); !Count.IsEmpty())
				{
					Parts.Last().Tag = Count;
				}
				continue;
			}
			if (RYScrap::Upper(Piece).StartsWith(HoldWords))
			{
				Part.Key = Parts.Last().Key; // the same key, held
			}
		}
		Finish(Part, Piece);
		Parts.Add(MoveTemp(Part));
	}
	return Parts;
}

void FRYKeyMark::Build(UWidgetTree* Tree, UCanvasPanel* Canvas, const FString& Name)
{
	*this = FRYKeyMark();
	Root = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *Name);
	Root->SetVisibility(ESlateVisibility::Collapsed);
	UCanvasPanelSlot* RootSlot = Canvas->AddChildToCanvas(Root);
	RootSlot->SetAutoSize(true);

	NamePlate = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), *(Name + TEXT("_Name")));
	NamePlate->SetBrush(RYKit::Plate(0.5f));
	NamePlate->SetPadding(FMargin(18.f, 6.f, 20.f, 10.f)); // the plate's own shadow is on the right and below
	NamePlate->SetVisibility(ESlateVisibility::Collapsed);
	NamePlate->SetContent(FRocketYardUIBuilder::MakeHeading(Tree, *(Name + TEXT("_Name_Txt")), FString(), 19));
	UVerticalBoxSlot* NameSlot = Root->AddChildToVerticalBox(NamePlate);
	NameSlot->SetHorizontalAlignment(HAlign_Left);
	NameSlot->SetPadding(FMargin(4.f, 0.f, 0.f, 2.f));

	auto Middle = [](UHorizontalBox* Row, UWidget* Child, float Before)
	{
		UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Child);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(Before, 0.f, 0.f, 0.f));
	};
	for (int32 i = 0; i < MostRows; ++i)
	{
		const FString RowName = FString::Printf(TEXT("%s_%d"), *Name, i);
		FRow& Row = Rows.AddDefaulted_GetRef();
		Row.Root = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(RowName + TEXT("_Row")));
		Row.Root->SetVisibility(ESlateVisibility::Collapsed);
		UVerticalBoxSlot* RowSlot = Root->AddChildToVerticalBox(Row.Root);
		RowSlot->SetPadding(FMargin(0.f, i > 0 ? -4.f : 0.f, 0.f, 0.f));

		USizeBox* Cell = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(RowName + TEXT("_Cell")));
		Cell->SetMinDesiredWidth(KeyCellWide);
		Cell->SetHeightOverride(KeyCellHigh);
		Row.Cell = Cell;
		UOverlay* Layers = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *(RowName + TEXT("_Layers")));
		Cell->AddChild(Layers);
		Row.Ring = Tree->ConstructWidget<UImage>(UImage::StaticClass(), *(RowName + TEXT("_Ring")));
		Row.Ring->SetVisibility(ESlateVisibility::Collapsed);
		UOverlaySlot* RingSlot = Layers->AddChildToOverlay(Row.Ring);
		RingSlot->SetHorizontalAlignment(HAlign_Center);
		RingSlot->SetVerticalAlignment(VAlign_Center);
		RingSlot->SetPadding(FMargin((KeyCellWide - KeyRingSize) * 0.5f, (KeyCellHigh - KeyRingSize) * 0.5f));
		Row.Key = RYKit::Key(Tree, *(RowName + TEXT("_Key")), TEXT("E"), 26);
		UOverlaySlot* KeySlot = Layers->AddChildToOverlay(Row.Key);
		KeySlot->SetHorizontalAlignment(HAlign_Fill);
		KeySlot->SetVerticalAlignment(VAlign_Fill);
		Row.Mouse = Tree->ConstructWidget<UImage>(UImage::StaticClass(), *(RowName + TEXT("_Mouse")));
		UOverlaySlot* MouseSlot = Layers->AddChildToOverlay(Row.Mouse);
		MouseSlot->SetHorizontalAlignment(HAlign_Center);
		MouseSlot->SetVerticalAlignment(VAlign_Center);
		Middle(Row.Root, Cell, 0.f);

		Row.Tag = RYKit::PaperTag(Tree, *(RowName + TEXT("_Tag")), FString(), 20, true, -3.f);
		Middle(Row.Root, Row.Tag, -14.f); // its string goes behind the key
		Row.Tape = RYKit::TapeLine(Tree, *(RowName + TEXT("_Tape")), FString(), 19, i % 2 ? 1.f : -1.f);
		Middle(Row.Root, Row.Tape, 2.f);
	}
}

void FRYKeyMark::Write(const FString& Line, bool bWords, const FString& Name)
{
	Shown = Line;
	ShownName = Name;
	bShownWords = bWords;
	ShownKeys = RYKeys::Revision();
	Parts = RYKeyMarks::Read(Line);
	int32 Keys = 0;
	FString Called = Name;
	FString AllSaid;
	for (const FRYKeyPart& Part : Parts)
	{
		Keys += Part.Key.IsEmpty() ? 0 : 1;
		Called = Called.IsEmpty() ? Part.Name : Called;
	}
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		FRow& Row = Rows[i];
		const bool bUsed = Parts.IsValidIndex(i);
		Row.Root->SetVisibility(bUsed ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		if (!bUsed)
		{
			continue;
		}
		const FRYKeyPart& Part = Parts[i];
		const bool bKey = !Part.Key.IsEmpty();
		Row.Pressed = bKey ? KeyNamed(Part.Key) : FKey();
		Row.bDown = false;
		Row.Cell->SetVisibility(bKey ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		const bool bMouse = Row.Pressed.IsMouseButton();
		Row.Key->SetVisibility(bMouse ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		Row.Mouse->SetVisibility(bMouse ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		if (bMouse)
		{
			Row.Mouse->SetBrush(RYKit::Picture(Row.Pressed == EKeys::RightMouseButton ? TEXT("MouseRight") : TEXT("MouseLeft"), FVector2D(66.f, 86.f)));
		}
		else if (bKey)
		{
			const FString Letter = RYScrap::Upper(Part.Key);
			Cast<UTextBlock>(Row.Key->GetContent())->SetText(FText::FromString(RYKeys::Shown(Letter == TEXT("SPACE") ? FString(TEXT("BOŞLUK")) : Letter)));
			RYKit::SetKey(Row.Key, Part.bOff ? ERYKitKey::Off : ERYKitKey::Plain);
		}

		UTextBlock* TagText = Cast<UTextBlock>(Row.Tag->GetContent());
		TagText->SetText(FText::FromString(Part.Tag));
		TagText->SetColorAndOpacity(FSlateColor(Part.bPoor ? RYKit::InkBad : Part.Tag.Contains(TEXT("$")) ? RYKit::InkGood : RYKit::Ink));
		Row.Tag->SetVisibility(Part.Tag.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);

		const bool bSays = bWords || Keys != 1 || !bKey || Parts.Num() > 1;
		const FString Said = !Part.Note.IsEmpty() && !(bSays && Keys > 1) ? Part.Note : bSays ? Part.Words : FString();
		AllSaid += Said;
		Cast<UTextBlock>(Row.Tape->GetContent())->SetText(FText::FromString(Said));
		Row.Tape->SetVisibility(Said.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
	}
	// not over a line that says it already ("Zar masası dolu")
	const bool bName = !Called.IsEmpty() && Keys > 0 && !RYScrap::Upper(AllSaid).Contains(RYScrap::Upper(Called));
	NamePlate->SetVisibility(bName ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	Cast<UTextBlock>(NamePlate->GetContent())->SetText(FText::FromString(Called));
}

void FRYKeyMark::Show(const FString& Line, bool bWords, float Progress, const APlayerController* PC, float DeltaTime, const FString& Name)
{
	if (!Root)
	{
		return;
	}
	const bool bWasHidden = bHidden;
	bHidden = Line.IsEmpty();
	if (bHidden)
	{
		if (!bWasHidden)
		{
			Root->SetVisibility(ESlateVisibility::Collapsed);
			On.Reset();
			bPlaced = false;
		}
		return;
	}
	if (bWasHidden)
	{
		Root->SetVisibility(ESlateVisibility::HitTestInvisible);
		Age = 0.f;
	}
	Age += DeltaTime;
	if (Line != Shown || bWords != bShownWords || Name != ShownName || ShownKeys != RYKeys::Revision())
	{
		Write(Line, bWords, Name);
	}

	// the ring belongs to the key that is held; without one, to the first
	int32 Held = Parts.IndexOfByPredicate([](const FRYKeyPart& Part) { return Part.bHold; });
	Held = Held != INDEX_NONE ? Held : Progress > 0.f ? Parts.IndexOfByPredicate([](const FRYKeyPart& Part) { return !Part.Key.IsEmpty(); }) : INDEX_NONE;
	for (int32 i = 0; i < FMath::Min(Rows.Num(), Parts.Num()); ++i)
	{
		FRow& Row = Rows[i];
		Row.Ring->SetVisibility(i == Held ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		if (i == Held)
		{
			RYKit::SetRing(Row.Ring, Progress, KeyRingSize); // G-243: every frame, without steps
		}
		const bool bDown = PC && Row.Pressed.IsValid() && !Parts[i].bOff && PC->IsInputKeyDown(Row.Pressed);
		if (bDown != Row.bDown)
		{
			Row.bDown = bDown;
			if (Row.Pressed.IsMouseButton())
			{
				Row.Mouse->SetRenderTranslation(FVector2D(0.f, bDown ? 4.f : 0.f));
			}
			else
			{
				RYKit::SetKey(Row.Key, bDown ? ERYKitKey::Lit : ERYKitKey::Plain);
				Row.Key->SetRenderTranslation(FVector2D(0.f, bDown ? 4.f : 0.f));
			}
		}
	}
}

void FRYKeyMark::Follow(const FHitResult& Hit)
{
	Follow(Hit.GetActor(), RYKeyMarks::PlaceOn(Hit));
}

void FRYKeyMark::Follow(const AActor* Thing, const FVector& Place)
{
	const USceneComponent* Now = Thing ? Thing->GetRootComponent() : nullptr;
	const FTransform At = Now ? Now->GetComponentTransform() : FTransform::Identity;
	if (!bPlaced || On.Get() != Now || FVector::DistSquared(At.TransformPosition(Local), Place) > FMath::Square(SamePlace))
	{
		bPlaced = true;
		On = Now;
		Local = At.InverseTransformPosition(Place);
	}
}

void FRYKeyMark::PlaceOnThing(const APlayerController* PC, const FVector2D& Screen)
{
	if (bHidden || !Root || !PC || !bPlaced)
	{
		return;
	}
	const USceneComponent* Thing = On.Get();
	const FVector Place = Thing ? Thing->GetComponentTransform().TransformPosition(Local) : Local;
	FVector Eye;
	FRotator Look;
	PC->GetPlayerViewPoint(Eye, Look);
	FVector2D At;
	if (!UWidgetLayoutLibrary::ProjectWorldLocationToWidgetPosition(const_cast<APlayerController*>(PC), Place, At, false))
	{
		At = Screen * 0.5f;
	}
	At.X = FMath::Clamp(At.X, 70.0, FMath::Max(70.0, Screen.X - 260.0));
	At.Y = FMath::Clamp(At.Y, 185.0, FMath::Max(185.0, Screen.Y - 210.0)); // clear of the money box and the tools
	const float Scale = FMath::GetMappedRangeValueClamped(FVector2D(90.0, 320.0), FVector2D(0.9, 0.66), FVector::Dist(Eye, Place));
	LastScale = Scale * FMath::InterpEaseOut(0.8f, 1.f, FMath::Clamp(Age / 0.12f, 0.f, 1.f), 2.f);
	Root->SetRenderTransformPivot(FVector2D::ZeroVector);
	Root->SetRenderScale(FVector2D(LastScale));
	if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(Root->Slot))
	{
		// the key itself stands there; a line without a key stands there with its middle
		const bool bNoKey = Parts.Num() == 1 && Parts[0].Key.IsEmpty();
		const double Over = NamePlate->GetVisibility() == ESlateVisibility::Collapsed ? 0.0 : NamePlate->GetDesiredSize().Y + 2.0; // the name is above that place
		S->SetPosition(At - ((bNoKey ? FVector2D(Root->GetDesiredSize()) : FVector2D(KeyCellWide, KeyCellHigh)) * 0.5 + FVector2D(0.0, Over)) * LastScale);
	}
}

void FRYKeyMark::PlaceAt(const FVector2D& LowerLeft, float Scale)
{
	if (bHidden || !Root)
	{
		return;
	}
	Root->SetRenderTransformPivot(FVector2D(0.f, 1.f));
	Root->SetRenderScale(FVector2D(Scale));
	if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(Root->Slot))
	{
		S->SetAlignment(FVector2D(0.f, 1.f));
		S->SetPosition(LowerLeft);
	}
}
