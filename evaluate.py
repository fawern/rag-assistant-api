import requests
import csv
import json
import time
from datetime import datetime
from typing import List, Dict
import os
from config.settings import settings

API_URL = "http://localhost:8000"


def load_csv_questions(filepath: str = "boeing_737_test_set.csv") -> List[Dict]:

    questions = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, 1):
                questions.append({
                    "id": idx,
                    "question": row['Question'],
                    "expected_answer": row['Labelled Answer'],
                    "expected_pages": row['Page reference']
                })
        
        print(f"Loaded {len(questions)} questions from CSV")
        return questions
        
    except FileNotFoundError:
        print(f"Error: {filepath} not found")
        return []
    except Exception as e:
        print(f"Error loading CSV: {str(e)}")
        return []


def test_question(question_data: Dict) -> Dict:

    question = question_data['question']
    q_id = question_data['id']
    
    print(f"Question {q_id}: {question[:80]}")
    
    start_time = time.time()
    
    try:
        response = requests.post(
            f"{API_URL}/query",
            json={
                "question": question
            },
            headers={"Content-Type": "application/json"},
            timeout=60
        )
        response.raise_for_status()
        
        elapsed_time = time.time() - start_time
        data = response.json()
        
        expected_pages = question_data['expected_pages']

        expected_pages_list = []
        if expected_pages:
            expected_pages_list = [int(p.strip()) for p in str(expected_pages).split(',')]
        
        retrieved_pages = data['pages']
        page_scores = data.get('page_scores', {})  # Get similarity scores
        correct_pages = set(expected_pages_list) & set(retrieved_pages)
        
        if len(expected_pages_list) > 0:
            page_precision = len(correct_pages) / len(retrieved_pages) if retrieved_pages else 0
            page_recall = len(correct_pages) / len(expected_pages_list) if expected_pages_list else 0
            
        else:
            page_precision = 0
            page_recall = 0
        
        # Get context type from response (if available) or set as unknown
        context_type = data.get('context_type', 'AUTO-DETECT')
        used_images = data.get('used_images', None)
        
        result = {
            "question_id": q_id,
            "question": question,
            "expected_answer": question_data['expected_answer'],
            "generated_answer": data["answer"],
            "expected_pages": expected_pages_list,
            "retrieved_pages": retrieved_pages,
            "page_scores": page_scores,
            "correct_pages": list(correct_pages),
            "page_precision": round(page_precision, 3),
            "page_recall": round(page_recall, 3),
            "response_time": round(elapsed_time, 2),
            "context_type": context_type,
            "used_images": used_images,
            "status": "success"
        }
        

        print(f"\nSuccess in {elapsed_time:.2f}s")
        print(f"\nGenerated Answer:")
        print(f"{data['answer'][:200]}...")
        print(f"\nPage Comparison:")
        print(f"   Expected: {expected_pages_list}")
        print(f"   Retrieved: {retrieved_pages}")
        print(f"   Correct: {list(correct_pages)}")
        print(f"   Precision: {page_precision:.1%}, Recall: {page_recall:.1%}")


        if page_scores:
            sorted_pages_with_scores = sorted(
                page_scores.items(), 
                key=lambda x: x[1], 
                reverse=True
            )
            for page, score in sorted_pages_with_scores:
                is_correct = "CORRECT" if page in correct_pages else "INCORRECT"
                print(f"   Page {page}: {score:.4f} {is_correct}")
        else:
            print("   No similarity scores available")
        
        return result
        
    except requests.exceptions.Timeout:
        elapsed_time = time.time() - start_time
        print(f"Timeout after {elapsed_time:.2f}s")
        return {
            "question_id": q_id,
            "question": question,
            "status": "timeout",
            "response_time": elapsed_time
        }
        
    except Exception as e:
        elapsed_time = time.time() - start_time
        print(f"Error: {str(e)}")
        return {
            "question_id": q_id,
            "question": question,
            "status": "error",
            "error": str(e),
            "response_time": elapsed_time
        }


def calculate_metrics(results: List[Dict]) -> Dict:
    successful = [r for r in results if r['status'] == 'success']
    
    if not successful:
        return {
            "total_questions": len(results),
            "successful": 0,
            "failed": len(results),
            "avg_page_precision": 0,
            "avg_page_recall": 0,
            "avg_response_time": 0
        }
    
    avg_precision = sum(r['page_precision'] for r in successful) / len(successful)
    avg_recall = sum(r['page_recall'] for r in successful) / len(successful)
    avg_time = sum(r['response_time'] for r in successful) / len(successful)
    
    if avg_precision + avg_recall > 0:
        f1_score = 2 * (avg_precision * avg_recall) / (avg_precision + avg_recall)
    else:
        f1_score = 0
    
    return {
        "total_questions": len(results),
        "successful": len(successful),
        "failed": len(results) - len(successful),
        "avg_page_precision": round(avg_precision, 3),
        "avg_page_recall": round(avg_recall, 3),
        "f1_score": round(f1_score, 3),
        "avg_response_time": round(avg_time, 2)
    }


def print_summary(metrics: Dict, results: List[Dict]):


    print("\n" + "="*80)
    print("EVALUATION SUMMARY")
    print(f"Total Questions:        {metrics['total_questions']}")
    print(f"Successful:             {metrics['successful']}")
    print(f"Failed:                 {metrics['failed']}")
    print(f"Avg Page Precision:     {metrics['avg_page_precision']:.1%}")
    print(f"Avg Page Recall:        {metrics['avg_page_recall']:.1%}")
    print(f"F1 Score:               {metrics['f1_score']:.1%}")
    print(f"Avg Response Time:      {metrics['avg_response_time']:.2f}s")
    
    successful = [r for r in results if r['status'] == 'success']
    if successful and 'used_images' in successful[0]:
        image_count = sum(1 for r in successful if r.get('used_images'))
        text_count = len(successful) - image_count
        print(f"\nContext Usage:")
        print(f"  Images (diagrams/tables): {image_count} ({image_count/len(successful)*100:.0f}%)")
        print(f"  Text (procedures/lookups): {text_count} ({text_count/len(successful)*100:.0f}%)")
    
    print("="*80)
    
    print("\n" + "="*80)
    print("PER-QUESTION RESULTS")


    successful = [r for r in results if r['status'] == 'success']
    for r in successful:
        context = r.get('context_type', 'Unknown')
        print(f"\nQ{r['question_id']}: {r['question'][:60]}...")
        print(f"   Context Used: {context}")
        print(f"   Expected Pages: {r['expected_pages']}")
        print(f"   Retrieved Pages: {r['retrieved_pages']}")
        print(f"   Correct: {r['correct_pages']}")
        print(f"   Precision: {r['page_precision']:.1%}, Recall: {r['page_recall']:.1%}")



        if r.get('page_scores'):
            print(f"   Similarity Scores:")
            sorted_scores = sorted(r['page_scores'].items(), key=lambda x: x[1], reverse=True)
            for page, score in sorted_scores:
                is_correct = "CORRECT" if page in r['correct_pages'] else "INCORRECT"
                print(f"      Page {page}: {score:.4f} {is_correct}")


def get_system_info() -> Dict:
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        if response.status_code == 200:
            health_data = response.json()
            
            system_info = {
                "api_url": API_URL,
                "collection_info": health_data.get("collection_info", {}),
                "models": {
                    "generation_model": settings.gemini_model,
                    "embedding_model": settings.gemini_embedding_model
                },
                "top_k_results": settings.top_k_results,
                "similarity_threshold": settings.similarity_threshold,
                "chunk_size": settings.chunk_size,
                "chunk_overlap": settings.chunk_overlap
            }
            
            return system_info
        else:
            return {"error": "Could not retrieve system info"}
    except Exception as e:
        return {"error": str(e)}


def save_results(results: List[Dict], metrics: Dict, system_info: Dict):    
    vector_db = "Qdrant"
    
    timestamp = datetime.now().strftime("%m-%d-%Y_%H-%M")
    output_folder = "evaluation_results"
    filename = f"{output_folder}/evaluation_results_{timestamp}.json"

    os.makedirs(output_folder, exist_ok=True)
    
    output = {
        "timestamp": datetime.now().isoformat(),
        "system_configuration": {
            "llm_model": system_info.get('models', {}).get('generation_model', 'unknown'),
            "embedding_model": system_info.get('models', {}).get('embedding_model', 'unknown'),
            "vector_database": vector_db,
            "chunk_size": system_info.get('chunk_size', 'unknown'),
            "chunk_overlap": system_info.get('chunk_overlap', 'unknown'),
            "top_k_results": system_info.get('top_k_results', 'unknown'),
            "similarity_threshold": system_info.get('similarity_threshold', 'unknown'),
            "api_url": system_info.get('api_url', 'unknown'),
            "collection_info": system_info.get('collection_info', {})
        },
        "metrics": metrics,
        "results": results
    }
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {filename}")
    print(f"     System Configuration:")
    print(f"     - LLM Model: {output['system_configuration']['llm_model']}")
    print(f"     - Embedding Model: {output['system_configuration']['embedding_model']}")
    print(f"     - Vector Database: {output['system_configuration']['vector_database']}")
    print(f"     - Chunk Size: {output['system_configuration']['chunk_size']}")
    print(f"     - Chunk Overlap: {output['system_configuration']['chunk_overlap']}")
    print(f"     - Top-K: {output['system_configuration']['top_k_results']}")
    print(f"     - Similarity Threshold: {output['system_configuration']['similarity_threshold']}")


def main():
    
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        if response.status_code != 200:
            print("\nServer is not healthy")
            print("Please ensure the server is running: python main.py")
            return
        print("Server is healthy and ready")

    except requests.exceptions.RequestException:
        print("\nCannot connect to server")
        print("Please ensure the server is running: python main.py")
        return
    
    questions = load_csv_questions()
    if not questions:
        return
    
    print(f"\nTesting {len(questions)} questions")
    results = []
    
    for question_data in questions:
        result = test_question(question_data)
        results.append(result)
        time.sleep(0.5) 
    
    # Calculate metrics
    metrics = calculate_metrics(results)
    
    print_summary(metrics, results)
    
    system_info = get_system_info()
    
    save_results(results, metrics, system_info)
    
    print("\n" + "="*80)
    print("Evaluation Complete!")


if __name__ == "__main__":
    main()

